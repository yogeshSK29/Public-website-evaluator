import asyncio
import logging
import time
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse
from fastapi import APIRouter, Depends, HTTPException, Request, status, Response
from sqlalchemy.orm import Session
from sqlalchemy import text, desc, func
from app.db.database import get_db, engine, Base
from app.db.models import Website, Scan, Violation, AIRecommendation
from app.core.config import settings
from app.schemas.health_schema import HealthResponse
from app.schemas.scan_schema import (
    ScanRequest,
    ScanResponse,
    ScanSummaryResponse,
    ViolationResponse,
    AIRecommendationResponse,
)
from app.services.scanner import run_accessibility_scan
from app.services.scan_progress import scan_progress
from app.services.ai_service import (
    generate_recommendation_for_violation,
    generate_batch_recommendations,
    generate_fallback_recommendation,
    trigger_ai_cooldown,
)
from app.services.report_generator import generate_pdf_report
from app.core.security import normalize_url

logger = logging.getLogger("accessibility_evaluator.api")

# Ensure all database tables exist
Base.metadata.create_all(bind=engine)

router = APIRouter()

# Tracks active in-flight scans keyed by (normalized_url, wcag_level) to prevent duplicate browser runs
_ACTIVE_SCANS: Dict[Tuple[str, str], asyncio.Future] = {}


def _derive_ai_status(violations: List[Violation]) -> str:
    """Computes honest ai_status from actual saved recommendation sources."""
    if not violations:
        return "not_needed"
    if any(v.ai_recommendation and v.ai_recommendation.source == "gemini_ai" for v in violations):
        return "gemini_active"
    return "curated_fallback"


def serialize_violation(v: Violation, note: Optional[str] = None) -> ViolationResponse:
    """Helper to convert a Violation ORM model into ViolationResponse with its AIRecommendation."""
    rec = None
    if v.ai_recommendation:
        rec = AIRecommendationResponse(
            id=v.ai_recommendation.id,
            violation_id=v.id,
            source=v.ai_recommendation.source or "curated_wcag_knowledge_base",
            explanation=v.ai_recommendation.explanation,
            user_impact=v.ai_recommendation.user_impact,
            suggested_solution=v.ai_recommendation.suggested_solution,
            corrected_code=v.ai_recommendation.corrected_code,
            verification_steps=v.ai_recommendation.verification_steps,
            note=note,
        )

    return ViolationResponse(
        id=v.id,
        rule_id=v.rule_id,
        title=v.title,
        description=v.description,
        impact=v.impact,
        wcag_criteria=v.wcag_criteria,
        affected_element=v.affected_element,
        html_snippet=v.html_snippet,
        help_url=v.help_url,
        severity=v.severity,
        ai_recommendation=rec,
    )


@router.get("/health", response_model=HealthResponse, tags=["Health"])
def health_check(db: Session = Depends(get_db)):
    """Health check endpoint verifying system readiness and database connectivity."""
    db_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    return HealthResponse(
        status="healthy" if db_ok else "degraded",
        project=settings.PROJECT_NAME,
        version=settings.VERSION,
        environment=settings.ENVIRONMENT,
        database_connected=db_ok,
        details={
            "gemini_configured": bool(
                settings.GEMINI_API_KEY
                and settings.GEMINI_API_KEY.strip()
                and settings.GEMINI_API_KEY.strip() != "your-gemini-api-key-here"
            ),
            "max_scan_timeout": settings.MAX_SCAN_TIMEOUT_SECONDS,
            "navigation_timeout": settings.NAVIGATION_TIMEOUT_SECONDS,
            "axe_timeout": settings.AXE_TIMEOUT_SECONDS,
            "ai_timeout": settings.AI_RECOMMENDATION_TIMEOUT_SECONDS,
            "private_ips_blocked": settings.BLOCK_PRIVATE_IPS,
        },
    )


@router.get("/scan/progress/{job_id}", tags=["Accessibility Scanner"])
def get_scan_progress(job_id: str):
    """Returns real-time backend progress stages for an active or recently finished scan."""
    state = scan_progress.get(job_id)
    if not state:
        return {
            "job_id": job_id,
            "stage": "initializing_browser",
            "completed_stages": [],
            "status": "pending",
            "detail": "Waiting for scanner...",
            "ai_slow": False,
            "error": None,
            "elapsed_s": 0.0,
            "timings": {},
        }
    return state


@router.post("/scan", response_model=ScanResponse, tags=["Accessibility Scanner"])
async def create_scan(request: ScanRequest, http_request: Request, db: Session = Depends(get_db)):
    """
    Initiates an automated WCAG accessibility scan on a public website using Playwright and axe-core.
    Deduplicates concurrent active scans, persists core findings before optional AI remediation,
    tracks real backend progress stages, and falls back gracefully if Gemini is unavailable or slow.
    """
    t_request_start = time.perf_counter()
    clean_url = request.url.strip()
    wcag_level = (request.wcag_level or "AA").upper()
    job_id = request.job_id
    active_key = (normalize_url(clean_url), wcag_level)

    scan_progress.start(job_id, clean_url)

    # 1. If an identical scan is already actively running, attach to it instead of launching a duplicate browser
    in_flight = _ACTIVE_SCANS.get(active_key)
    if in_flight is not None and not in_flight.done():
        logger.info(f"Duplicate active scan request detected for {clean_url}. Awaiting in-flight scan.")
        scan_progress.update(job_id, "loading_webpage", "An audit for this URL is already running; waiting for its results...")
        try:
            shared_response = await in_flight
            scan_progress.update(job_id, "completed", "Audit completed.")
            return shared_response
        except Exception as exc:
            scan_progress.fail(job_id, str(exc))
            raise

    # 2. Prevent duplicate scans triggered within 10 seconds for the same URL
    recent_dup = (
        db.query(Scan)
        .join(Website)
        .filter(Website.url == clean_url)
        .filter(Scan.created_at >= datetime.now(timezone.utc) - timedelta(seconds=10))
        .order_by(desc(Scan.created_at))
        .first()
    )
    if recent_dup and recent_dup.scan_status == "completed":
        logger.info(f"Duplicate scan request within 10s detected for {clean_url}. Returning existing scan #{recent_dup.id}.")
        scan_progress.update(job_id, "completed", "Returned recent completed audit from within the last 10 seconds.")
        return ScanResponse(
            id=recent_dup.id,
            url=clean_url,
            domain=recent_dup.website.domain if recent_dup.website else urlparse(clean_url).netloc,
            accessibility_score=recent_dup.accessibility_score,
            total_violations=recent_dup.total_violations,
            critical_count=recent_dup.critical_count,
            serious_count=recent_dup.serious_count,
            moderate_count=recent_dup.moderate_count,
            minor_count=recent_dup.minor_count,
            passed_count=recent_dup.passed_count,
            scan_status=recent_dup.scan_status,
            error_message=recent_dup.error_message,
            ai_status=_derive_ai_status(recent_dup.violations),
            created_at=recent_dup.created_at,
            violations=[serialize_violation(v) for v in recent_dup.violations],
        )

    loop = asyncio.get_running_loop()
    active_future: asyncio.Future = loop.create_future()
    _ACTIVE_SCANS[active_key] = active_future

    def _on_progress(stage: str, detail: str) -> None:
        scan_progress.update(job_id, stage, detail)

    try:
        try:
            req_origin = str(http_request.base_url).rstrip("/") if http_request else None
            results = await run_accessibility_scan(
                clean_url,
                wcag_level,
                progress_cb=_on_progress,
                request_origin=req_origin,
            )
        except ValueError as val_err:
            logger.warning(f"URL validation rejected for {clean_url}: {str(val_err)}")
            scan_progress.fail(job_id, str(val_err))
            http_exc = HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err))
            if not active_future.done():
                active_future.set_exception(http_exc)
            raise http_exc
        except Exception as exc:
            import traceback
            err_type = type(exc).__name__
            err_msg = str(exc).strip()
            full_detail = f"{err_type}: {err_msg}" if err_msg else err_type
            logger.error(f"Scan execution failed for {clean_url}: {full_detail}\n{traceback.format_exc()}")

            # Record failed scan in database so history and dashboard remain consistent
            domain = urlparse(clean_url).netloc or "Target Portal"
            website = db.query(Website).filter(Website.url == clean_url).first()
            if not website:
                website = Website(url=clean_url, domain=domain)
                db.add(website)
                db.flush()

            failed_scan = Scan(
                website_id=website.id,
                accessibility_score=0.0,
                total_violations=0,
                critical_count=0,
                serious_count=0,
                moderate_count=0,
                minor_count=0,
                passed_count=0,
                scan_status="failed",
                error_message=f"Evaluation failed: {full_detail[:400]}",
            )
            db.add(failed_scan)
            db.commit()
            db.refresh(failed_scan)

            scan_progress.fail(job_id, failed_scan.error_message or "Evaluation failed")

            failed_resp = ScanResponse(
                id=failed_scan.id,
                url=clean_url,
                domain=domain,
                accessibility_score=0.0,
                total_violations=0,
                critical_count=0,
                serious_count=0,
                moderate_count=0,
                minor_count=0,
                passed_count=0,
                scan_status="failed",
                error_message=failed_scan.error_message,
                ai_status="skipped",
                created_at=failed_scan.created_at,
                violations=[],
            )
            if not active_future.done():
                active_future.set_result(failed_resp)
            return failed_resp

        # 3. Save Scan & Violation Findings to SQLite BEFORE waiting for optional AI remediation
        scan_progress.update(job_id, "saving_results", "Persisting accessibility score and detected violations...")
        t_db_start = time.perf_counter()

        domain = results["domain"]
        website = db.query(Website).filter(Website.url == clean_url).first()
        if not website:
            website = Website(url=clean_url, domain=domain)
            db.add(website)
            db.flush()

        scan_record = Scan(
            website_id=website.id,
            accessibility_score=results["accessibility_score"],
            total_violations=results["total_violations"],
            critical_count=results["critical_count"],
            serious_count=results["serious_count"],
            moderate_count=results["moderate_count"],
            minor_count=results["minor_count"],
            passed_count=results["passed_count"],
            scan_status="completed",
        )
        db.add(scan_record)
        db.flush()

        saved_violations: List[Violation] = []
        for v in results["violations"]:
            violation_record = Violation(
                scan_id=scan_record.id,
                rule_id=v["rule_id"],
                title=v["title"],
                description=v["description"],
                impact=v["impact"],
                wcag_criteria=v.get("wcag_criteria"),
                affected_element=v.get("affected_element"),
                html_snippet=v.get("html_snippet"),
                help_url=v.get("help_url"),
                severity=v["severity"],
            )
            db.add(violation_record)
            saved_violations.append(violation_record)

        # Single atomic commit for scan + violations (no N+1 refresh queries)
        db.commit()
        t_db_save = time.perf_counter() - t_db_start

        # 4. Optional AI Remediation Phase (strictly bounded; scan findings already persisted)
        t_ai_start = time.perf_counter()
        batch_recs: Dict[str, dict] = {}
        ai_status = "not_needed"

        if saved_violations:
            scan_progress.update(
                job_id,
                "generating_remediation",
                "Generating remediation guidance for detected violations...",
                ai_slow=False,
            )

            violation_dicts = [
                {
                    "rule_id": v.rule_id,
                    "title": v.title,
                    "description": v.description,
                    "severity": v.severity,
                    "impact": v.impact,
                    "wcag_criteria": v.wcag_criteria,
                    "affected_element": v.affected_element,
                    "html_snippet": v.html_snippet,
                }
                for v in saved_violations
            ]

            ai_timeout = max(2.0, float(settings.AI_RECOMMENDATION_TIMEOUT_SECONDS))

            async def _flag_ai_slow() -> None:
                await asyncio.sleep(2.5)
                scan_progress.update(
                    job_id,
                    "generating_remediation",
                    "Scan findings are saved. Gemini AI is taking extra time — will fall back to curated WCAG guidance if it exceeds the time limit.",
                    ai_slow=True,
                )

            slow_watcher = asyncio.create_task(_flag_ai_slow())
            try:
                batch_recs = await asyncio.wait_for(
                    asyncio.to_thread(generate_batch_recommendations, violation_dicts, max_rules=5),
                    timeout=ai_timeout,
                )
                if any(r.get("source") == "gemini_ai" for r in batch_recs.values()):
                    ai_status = "gemini_active"
                else:
                    ai_status = "curated_fallback"
            except asyncio.TimeoutError:
                logger.warning(
                    f"AI recommendation batch generation exceeded {ai_timeout}s timeout. "
                    "Falling back immediately to curated WCAG guidance."
                )
                trigger_ai_cooldown(f"Gemini AI exceeded {ai_timeout:.0f}s time limit. Curated WCAG 2.2 guidance displayed.")
                ai_status = "curated_fallback"
            except Exception as exc:
                logger.warning(
                    f"AI recommendation batch generation failed ({type(exc).__name__}: {exc}). "
                    "Using curated WCAG guidance."
                )
                ai_status = "curated_fallback"
            finally:
                slow_watcher.cancel()

            # Save recommendations for all violations in one batch commit
            for v_rec in saved_violations:
                rec_data = batch_recs.get(v_rec.rule_id)
                if not rec_data:
                    rec_data = generate_fallback_recommendation(
                        v_rec.rule_id, v_rec.title, v_rec.description, v_rec.html_snippet or ""
                    )

                ai_rec = AIRecommendation(
                    violation_id=v_rec.id,
                    source=rec_data.get("source", "curated_wcag_knowledge_base"),
                    explanation=rec_data.get("explanation", v_rec.description),
                    user_impact=rec_data.get("user_impact"),
                    suggested_solution=rec_data.get("suggested_solution", ""),
                    corrected_code=rec_data.get("corrected_code"),
                    verification_steps=rec_data.get("verification_steps"),
                )
                db.add(ai_rec)
                v_rec.ai_recommendation = ai_rec

            db.commit()

        t_ai = time.perf_counter() - t_ai_start
        t_total = time.perf_counter() - t_request_start

        timings = dict(results.get("timings", {}))
        timings.update({
            "db_save_s": round(t_db_save, 3),
            "ai_s": round(t_ai, 3),
            "total_s": round(t_total, 3),
        })

        scan_progress.update(
            job_id,
            "completed",
            f"Completed in {timings['total_s']}s ({len(saved_violations)} violations).",
            ai_slow=False,
            timings=timings,
        )

        # Build response cleanly without triggering extra lazy reloads
        serialized_violations = [
            serialize_violation(
                v,
                note=(batch_recs.get(v.rule_id) or {}).get("note"),
            )
            for v in saved_violations
        ]

        response_obj = ScanResponse(
            id=scan_record.id,
            url=website.url,
            domain=website.domain,
            accessibility_score=scan_record.accessibility_score,
            total_violations=scan_record.total_violations,
            critical_count=scan_record.critical_count,
            serious_count=scan_record.serious_count,
            moderate_count=scan_record.moderate_count,
            minor_count=scan_record.minor_count,
            passed_count=scan_record.passed_count,
            scan_status=scan_record.scan_status,
            ai_status=ai_status,
            created_at=scan_record.created_at,
            violations=serialized_violations,
            scan_timings=timings,
        )
        if not active_future.done():
            active_future.set_result(response_obj)
        return response_obj
    finally:
        if _ACTIVE_SCANS.get(active_key) is active_future:
            del _ACTIVE_SCANS[active_key]


@router.post("/ai/recommendations/{scan_id}", response_model=ScanResponse, tags=["AI Recommendations"])
async def generate_scan_recommendations(scan_id: int, db: Session = Depends(get_db)):
    """
    Generates or refreshes AI recommendations for missing or fallback violations in an existing scan.
    """
    scan = db.query(Scan).filter(Scan.id == scan_id).first()
    if not scan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scan record not found")

    target_violations = [
        v for v in scan.violations
        if not v.ai_recommendation or v.ai_recommendation.source != "gemini_ai"
    ]
    batch_recs: Dict[str, dict] = {}
    if target_violations:
        violation_dicts = [
            {
                "rule_id": v.rule_id,
                "title": v.title,
                "description": v.description,
                "severity": v.severity,
                "impact": v.impact,
                "wcag_criteria": v.wcag_criteria,
                "affected_element": v.affected_element,
                "html_snippet": v.html_snippet,
            }
            for v in target_violations
        ]
        ai_timeout = max(2.0, float(settings.AI_RECOMMENDATION_TIMEOUT_SECONDS))
        try:
            batch_recs = await asyncio.wait_for(
                asyncio.to_thread(
                    generate_batch_recommendations,
                    violation_dicts,
                    max_rules=5,
                    bypass_cooldown=True,
                ),
                timeout=ai_timeout,
            )
        except Exception:
            batch_recs = {}

        for v in target_violations:
            rec_data = batch_recs.get(v.rule_id)
            if not rec_data:
                rec_data = generate_fallback_recommendation(
                    v.rule_id, v.title, v.description, v.html_snippet or ""
                )
            if v.ai_recommendation:
                v.ai_recommendation.source = rec_data.get("source", "curated_wcag_knowledge_base")
                v.ai_recommendation.explanation = rec_data.get("explanation", v.description)
                v.ai_recommendation.user_impact = rec_data.get("user_impact")
                v.ai_recommendation.suggested_solution = rec_data.get("suggested_solution", "")
                v.ai_recommendation.corrected_code = rec_data.get("corrected_code")
                v.ai_recommendation.verification_steps = rec_data.get("verification_steps")
            else:
                ai_rec = AIRecommendation(
                    violation_id=v.id,
                    source=rec_data.get("source", "curated_wcag_knowledge_base"),
                    explanation=rec_data.get("explanation", v.description),
                    user_impact=rec_data.get("user_impact"),
                    suggested_solution=rec_data.get("suggested_solution", ""),
                    corrected_code=rec_data.get("corrected_code"),
                    verification_steps=rec_data.get("verification_steps"),
                )
                db.add(ai_rec)
                v.ai_recommendation = ai_rec

        db.commit()

    return ScanResponse(
        id=scan.id,
        url=scan.website.url,
        domain=scan.website.domain,
        accessibility_score=scan.accessibility_score,
        total_violations=scan.total_violations,
        critical_count=scan.critical_count,
        serious_count=scan.serious_count,
        moderate_count=scan.moderate_count,
        minor_count=scan.minor_count,
        passed_count=scan.passed_count,
        scan_status=scan.scan_status,
        error_message=scan.error_message,
        ai_status=_derive_ai_status(scan.violations),
        created_at=scan.created_at,
        violations=[
            serialize_violation(v, note=(batch_recs.get(v.rule_id) or {}).get("note"))
            for v in scan.violations
        ],
    )


@router.post("/ai/recommendations/violation/{violation_id}", response_model=AIRecommendationResponse, tags=["AI Recommendations"])
async def generate_single_violation_recommendation(violation_id: int, db: Session = Depends(get_db)):
    """
    Generates an AI recommendation on demand for a single violation.
    """
    v = db.query(Violation).filter(Violation.id == violation_id).first()
    if not v:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Violation not found")

    if v.ai_recommendation and v.ai_recommendation.source == "gemini_ai":
        return AIRecommendationResponse(
            id=v.ai_recommendation.id,
            violation_id=v.id,
            source=v.ai_recommendation.source,
            explanation=v.ai_recommendation.explanation,
            user_impact=v.ai_recommendation.user_impact,
            suggested_solution=v.ai_recommendation.suggested_solution,
            corrected_code=v.ai_recommendation.corrected_code,
            verification_steps=v.ai_recommendation.verification_steps,
        )

    rec_data = await asyncio.to_thread(
        generate_recommendation_for_violation,
        rule_id=v.rule_id,
        title=v.title,
        description=v.description,
        impact=v.impact,
        wcag_criteria=v.wcag_criteria,
        affected_element=v.affected_element,
        html_snippet=v.html_snippet,
        bypass_cooldown=True,
    )
    if v.ai_recommendation:
        v.ai_recommendation.source = rec_data.get("source", "curated_wcag_knowledge_base")
        v.ai_recommendation.explanation = rec_data.get("explanation", v.description)
        v.ai_recommendation.user_impact = rec_data.get("user_impact")
        v.ai_recommendation.suggested_solution = rec_data.get("suggested_solution", "")
        v.ai_recommendation.corrected_code = rec_data.get("corrected_code")
        v.ai_recommendation.verification_steps = rec_data.get("verification_steps")
        ai_rec = v.ai_recommendation
    else:
        ai_rec = AIRecommendation(
            violation_id=v.id,
            source=rec_data.get("source", "curated_wcag_knowledge_base"),
            explanation=rec_data.get("explanation", v.description),
            user_impact=rec_data.get("user_impact"),
            suggested_solution=rec_data.get("suggested_solution", ""),
            corrected_code=rec_data.get("corrected_code"),
            verification_steps=rec_data.get("verification_steps"),
        )
        db.add(ai_rec)
    db.commit()
    db.refresh(ai_rec)

    return AIRecommendationResponse(
        id=ai_rec.id,
        violation_id=v.id,
        source=ai_rec.source,
        explanation=ai_rec.explanation,
        user_impact=ai_rec.user_impact,
        suggested_solution=ai_rec.suggested_solution,
        corrected_code=ai_rec.corrected_code,
        verification_steps=ai_rec.verification_steps,
        note=rec_data.get("note"),
    )


@router.get("/scan/{scan_id}", response_model=ScanResponse, tags=["Accessibility Scanner"])
def get_scan(scan_id: int, db: Session = Depends(get_db)):
    """Retrieve detailed scan findings by scan ID, including AI recommendations."""
    scan = db.query(Scan).filter(Scan.id == scan_id).first()
    if not scan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scan record not found")

    return ScanResponse(
        id=scan.id,
        url=scan.website.url,
        domain=scan.website.domain,
        accessibility_score=scan.accessibility_score,
        total_violations=scan.total_violations,
        critical_count=scan.critical_count,
        serious_count=scan.serious_count,
        moderate_count=scan.moderate_count,
        minor_count=scan.minor_count,
        passed_count=scan.passed_count,
        scan_status=scan.scan_status,
        error_message=scan.error_message,
        ai_status=_derive_ai_status(scan.violations),
        created_at=scan.created_at,
        violations=[serialize_violation(v) for v in scan.violations],
    )


@router.get("/history", response_model=List[ScanSummaryResponse], tags=["History"])
@router.get("/scans", response_model=List[ScanSummaryResponse], tags=["History"])
def get_scan_history(limit: int = 50, db: Session = Depends(get_db)):
    """Retrieve archived scan history."""
    scans = db.query(Scan).order_by(desc(Scan.created_at)).limit(limit).all()
    return [
        ScanSummaryResponse(
            id=s.id,
            url=s.website.url,
            domain=s.website.domain,
            accessibility_score=s.accessibility_score,
            total_violations=s.total_violations,
            critical_count=s.critical_count,
            serious_count=s.serious_count,
            moderate_count=s.moderate_count,
            minor_count=s.minor_count,
            passed_count=s.passed_count,
            scan_status=s.scan_status,
            error_message=s.error_message,
            created_at=s.created_at,
        )
        for s in scans
    ]


@router.get("/report/pdf/{scan_id}", tags=["Reports"])
@router.get("/scan/{scan_id}/report", tags=["Reports"])
def download_pdf_report(scan_id: int, db: Session = Depends(get_db)):
    """
    Generates and downloads a comprehensive, branded PDF accessibility audit report
    for an audited scan using ReportLab.
    """
    scan = db.query(Scan).filter(Scan.id == scan_id).first()
    if not scan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scan record not found")

    pdf_buffer = generate_pdf_report(scan)
    pdf_bytes = pdf_buffer.getvalue()

    domain_slug = scan.website.domain.replace(".", "_") if scan.website else f"scan_{scan.id}"
    filename = f"AccessPulse-Report-{domain_slug}-{scan.id}.pdf"

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Access-Control-Expose-Headers": "Content-Disposition",
        },
    )


@router.get("/analytics", tags=["Analytics"])
def get_evaluation_analytics(db: Session = Depends(get_db)):
    """
    Returns aggregated analytics comparing accessibility scores, unique websites, and violation trends across scans.
    """
    total_scans = db.query(Scan).count()
    if total_scans == 0:
        return {
            "total_scans": 0,
            "unique_websites": 0,
            "average_score": 0.0,
            "score_tiers": {"good": 0, "moderate": 0, "poor": 0},
            "recent_trend": [],
            "top_violated_rules": [],
        }

    scans = db.query(Scan).order_by(desc(Scan.created_at)).all()
    avg_score = round(sum(s.accessibility_score for s in scans) / len(scans), 1)

    all_scan_urls = [s.website.url for s in scans if s.website and s.website.url]
    unique_urls = set(normalize_url(u) for u in all_scan_urls)
    unique_websites_count = len(unique_urls)

    good_count = sum(1 for s in scans if s.accessibility_score >= 80)
    moderate_count = sum(1 for s in scans if 50 <= s.accessibility_score < 80)
    poor_count = sum(1 for s in scans if s.accessibility_score < 50)

    rule_counts = (
        db.query(Violation.rule_id, Violation.title, func.count(Violation.id).label("count"))
        .group_by(Violation.rule_id, Violation.title)
        .order_by(desc("count"))
        .limit(5)
        .all()
    )

    top_rules = [
        {"rule_id": r[0], "title": r[1], "count": r[2]}
        for r in rule_counts
    ]

    recent_trend = [
        {
            "id": s.id,
            "domain": s.website.domain if s.website else "Domain",
            "score": s.accessibility_score,
            "violations": s.total_violations,
            "date": s.created_at.strftime("%b %d, %H:%M") if s.created_at else "",
        }
        for s in reversed(scans[:10])
    ]

    return {
        "total_scans": total_scans,
        "unique_websites": unique_websites_count,
        "average_score": avg_score,
        "score_tiers": {
            "good": good_count,
            "moderate": moderate_count,
            "poor": poor_count,
        },
        "recent_trend": recent_trend,
        "top_violated_rules": top_rules,
    }


@router.delete("/scan/{scan_id}", tags=["History"])
@router.delete("/scans/{scan_id}", tags=["History"])
def delete_scan(scan_id: int, db: Session = Depends(get_db)):
    """
    Deletes an individual scan and all its associated violations and recommendations.
    Cleans up orphaned website records automatically to maintain database integrity.
    """
    scan = db.query(Scan).filter(Scan.id == scan_id).first()
    if not scan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scan record not found")

    website = scan.website
    website_id = website.id if website else None

    db.delete(scan)
    db.flush()

    if website_id and db.query(Scan).filter(Scan.website_id == website_id).count() == 0:
        orphan_website = db.query(Website).filter(Website.id == website_id).first()
        if orphan_website:
            db.delete(orphan_website)

    db.commit()
    logger.info(f"Scan #{scan_id} and associated records deleted successfully.")
    return {"status": "success", "message": f"Scan #{scan_id} deleted successfully", "deleted_id": scan_id, "deleted_scan_id": scan_id}


@router.delete("/history", tags=["History"])
@router.delete("/scans", tags=["History"])
def clear_all_history(db: Session = Depends(get_db)):
    """
    Safely clears all scan history, violations, recommendations, and websites in an atomic transaction.
    """
    total_deleted = db.query(Scan).count()
    db.query(AIRecommendation).delete(synchronize_session=False)
    db.query(Violation).delete(synchronize_session=False)
    db.query(Scan).delete(synchronize_session=False)
    db.query(Website).delete(synchronize_session=False)
    db.commit()
    logger.info(f"All scan history cleared ({total_deleted} scans removed).")
    return {"status": "success", "message": "All scan history cleared successfully", "deleted_count": total_deleted}
