"""
Thread-safe scan progress tracker with serverless PostgreSQL persistence.
- Local development: fast in-memory tracking (zero extra DB writes).
- Vercel serverless (VERCEL env set): persists stage transitions to the `scan_jobs`
  table in Neon PostgreSQL so GET /api/scan/progress/{job_id} returns accurate
  live stages even when served by a different serverless instance.
"""
import os
import json
import time
import threading
import logging
from typing import Dict, Any, List, Optional

logger = logging.getLogger("accessibility_evaluator.progress")

ORDERED_STAGES: List[Dict[str, str]] = [
    {"id": "initializing_browser", "label": "Initializing browser"},
    {"id": "loading_webpage", "label": "Loading webpage"},
    {"id": "preparing_analysis", "label": "Preparing accessibility analysis"},
    {"id": "running_axe", "label": "Running axe-core checks"},
    {"id": "processing_violations", "label": "Processing accessibility violations"},
    {"id": "saving_results", "label": "Saving scan results"},
    {"id": "generating_remediation", "label": "Generating remediation guidance"},
    {"id": "completed", "label": "Completed"},
]

_STAGE_INDEX = {s["id"]: idx for idx, s in enumerate(ORDERED_STAGES)}
_TTL_SECONDS = 900  # Keep finished job records for 15 minutes max


def _use_db_persistence() -> bool:
    return bool(os.environ.get("VERCEL"))


class ScanProgressTracker:
    def __init__(self, force_db: Optional[bool] = None) -> None:
        self._lock = threading.Lock()
        self._jobs: Dict[str, Dict[str, Any]] = {}
        self._force_db = force_db

    def _should_persist_db(self) -> bool:
        if self._force_db is not None:
            return self._force_db
        return _use_db_persistence()

    def _prune_locked(self, now: float) -> None:
        expired = [
            jid for jid, data in self._jobs.items()
            if (now - data["updated_at"]) > _TTL_SECONDS
        ]
        for jid in expired:
            del self._jobs[jid]

    def _db_upsert(self, job: Dict[str, Any]) -> None:
        if not self._should_persist_db():
            return
        try:
            from app.db.database import SessionLocal
            from app.db.models import ScanJob

            db = SessionLocal()
            try:
                row = db.query(ScanJob).filter(ScanJob.job_id == job["job_id"]).first()
                if not row:
                    row = ScanJob(
                        job_id=job["job_id"],
                        url=job["url"],
                        started_at=job["started_at"],
                        updated_at=job["updated_at"],
                    )
                    db.add(row)
                row.stage = job["stage"]
                row.completed_stages_json = json.dumps(job["completed_stages"])
                row.status = job["status"]
                row.detail = job["detail"]
                row.ai_slow = bool(job["ai_slow"])
                row.error = job["error"]
                row.timings_json = json.dumps(job["timings"])
                row.updated_at = job["updated_at"]
                db.commit()
            finally:
                db.close()
        except Exception as exc:
            logger.debug(f"Progress DB upsert skipped ({type(exc).__name__}: {exc})")

    def _db_get(self, job_id: str) -> Optional[Dict[str, Any]]:
        if not self._should_persist_db():
            return None
        try:
            from app.db.database import SessionLocal
            from app.db.models import ScanJob

            db = SessionLocal()
            try:
                row = db.query(ScanJob).filter(ScanJob.job_id == job_id).first()
                if not row:
                    return None
                return {
                    "job_id": row.job_id,
                    "url": row.url,
                    "stage": row.stage,
                    "completed_stages": json.loads(row.completed_stages_json or "[]"),
                    "status": row.status,
                    "detail": row.detail,
                    "ai_slow": bool(row.ai_slow),
                    "error": row.error,
                    "elapsed_s": round(max(0.0, time.time() - row.started_at), 1),
                    "timings": json.loads(row.timings_json or "{}"),
                }
            finally:
                db.close()
        except Exception as exc:
            logger.debug(f"Progress DB read skipped ({type(exc).__name__}: {exc})")
            return None

    def start(self, job_id: Optional[str], url: str) -> None:
        if not job_id:
            return
        now = time.time()
        job = {
            "job_id": job_id,
            "url": url,
            "stage": "initializing_browser",
            "completed_stages": [],
            "status": "running",
            "detail": "Validating target URL and preparing browser context...",
            "ai_slow": False,
            "error": None,
            "started_at": now,
            "updated_at": now,
            "timings": {},
        }
        with self._lock:
            self._prune_locked(now)
            self._jobs[job_id] = job
        self._db_upsert(job)

    def update(
        self,
        job_id: Optional[str],
        stage: str,
        detail: Optional[str] = None,
        ai_slow: Optional[bool] = None,
        timings: Optional[Dict[str, Any]] = None,
    ) -> None:
        if not job_id:
            return
        now = time.time()
        snapshot = None
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            new_idx = _STAGE_INDEX.get(stage)
            if new_idx is not None:
                job["completed_stages"] = [s["id"] for s in ORDERED_STAGES[:new_idx]]
            job["stage"] = stage
            if detail is not None:
                job["detail"] = detail
            if ai_slow is not None:
                job["ai_slow"] = ai_slow
            if timings:
                job["timings"].update(timings)
            if stage == "completed":
                job["status"] = "completed"
                job["completed_stages"] = [s["id"] for s in ORDERED_STAGES]
            job["updated_at"] = now
            snapshot = dict(job)
        if snapshot:
            self._db_upsert(snapshot)

    def fail(self, job_id: Optional[str], error: str) -> None:
        if not job_id:
            return
        now = time.time()
        snapshot = None
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            job["status"] = "failed"
            job["error"] = error
            job["detail"] = error
            job["updated_at"] = now
            snapshot = dict(job)
        if snapshot:
            self._db_upsert(snapshot)

    def get(self, job_id: str) -> Optional[Dict[str, Any]]:
        if self._should_persist_db():
            db_state = self._db_get(job_id)
            if db_state is not None:
                return db_state
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return None
            return {
                "job_id": job["job_id"],
                "url": job["url"],
                "stage": job["stage"],
                "completed_stages": list(job["completed_stages"]),
                "status": job["status"],
                "detail": job["detail"],
                "ai_slow": job["ai_slow"],
                "error": job["error"],
                "elapsed_s": round(max(0.0, time.time() - job["started_at"]), 1),
                "timings": dict(job["timings"]),
            }


scan_progress = ScanProgressTracker()
