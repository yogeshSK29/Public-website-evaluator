"""
Unit tests verifying Vercel-only + Neon PostgreSQL deployment readiness:
1. api/index.py ASGI entrypoint loads FastAPI app and preserves all /api/* and /docs routes.
2. Node.js Chromium runner JSON normalization matches local scanner schema 100%.
3. Runner URL resolution uses local Playwright locally and Node runner on Vercel.
4. Neon postgres:// URL normalization works cleanly.
5. Serverless DB-backed ScanProgressTracker persists and reads across separate instances.
"""
import os
import sys
import uuid
from unittest.mock import patch
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.services.scanner import _normalize_runner_result, _resolve_node_runner_url
from app.services.scan_progress import ScanProgressTracker


def test_vercel_api_index_entrypoint_and_routes():
    root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    if root_dir not in sys.path:
        sys.path.insert(0, root_dir)

    import importlib
    api_index = importlib.import_module("api.index")
    assert hasattr(api_index, "app")

    client = TestClient(api_index.app)
    health_resp = client.get("/api/health")
    assert health_resp.status_code == 200
    assert health_resp.json()["status"] == "healthy"

    docs_resp = client.get("/docs")
    assert docs_resp.status_code == 200

    openapi_resp = client.get("/openapi.json")
    assert openapi_resp.status_code == 200


def test_node_runner_payload_matches_local_scanner_schema():
    sample_node_payload = {
        "url": "https://www.w3.org/WAI/",
        "domain": "www.w3.org",
        "accessibility_score": 90.0,
        "total_violations": 1,
        "critical_count": 1,
        "serious_count": 0,
        "moderate_count": 0,
        "minor_count": 0,
        "passed_count": 18,
        "scan_status": "completed",
        "violations": [
            {
                "rule_id": "image-alt",
                "title": "Images must have alternate text",
                "description": "Ensures <img> elements have alternate text",
                "impact": "critical",
                "wcag_criteria": "WCAG2A, WCAG111",
                "affected_element": "img.hero",
                "html_snippet": "<img class='hero' src='a.png'>",
                "help_url": "https://dequeuniversity.com/rules/axe/4.10/image-alt",
                "severity": "critical",
            }
        ],
        "timings": {
            "browser_init_s": 0.4,
            "navigation_s": 0.8,
            "readiness_s": 0.3,
            "axe_s": 0.4,
            "scanner_total_s": 1.9,
        },
    }

    normalized = _normalize_runner_result(sample_node_payload, "https://www.w3.org/WAI/")
    expected_keys = {
        "url",
        "domain",
        "accessibility_score",
        "total_violations",
        "critical_count",
        "serious_count",
        "moderate_count",
        "minor_count",
        "passed_count",
        "scan_status",
        "violations",
        "timings",
    }
    assert set(normalized.keys()) == expected_keys
    assert normalized["accessibility_score"] == 90.0
    assert normalized["total_violations"] == 1
    assert normalized["critical_count"] == 1
    assert normalized["passed_count"] == 18
    assert len(normalized["violations"]) == 1
    assert normalized["violations"][0]["rule_id"] == "image-alt"
    assert normalized["violations"][0]["severity"] == "critical"


def test_runner_url_resolution_local_vs_vercel():
    with patch.dict(os.environ, {}, clear=False):
        os.environ.pop("VERCEL", None)
        os.environ.pop("VERCEL_URL", None)
        os.environ.pop("VERCEL_PROJECT_PRODUCTION_URL", None)
        assert _resolve_node_runner_url() is None

    with patch.dict(
        os.environ,
        {"VERCEL": "1", "VERCEL_PROJECT_PRODUCTION_URL": "accesspulse.vercel.app"},
        clear=False,
    ):
        assert _resolve_node_runner_url() == "https://accesspulse.vercel.app/api/scan-runner"
        assert (
            _resolve_node_runner_url(request_origin="https://preview-123.vercel.app")
            == "https://preview-123.vercel.app/api/scan-runner"
        )


def test_neon_postgres_url_normalization():
    s1 = Settings(DATABASE_URL="postgres://user:pass@ep-demo-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require")
    assert s1.DATABASE_URL.startswith("postgresql+psycopg://")
    assert "ep-demo-pooler.us-east-2.aws.neon.tech" in s1.DATABASE_URL

    s2 = Settings(DATABASE_URL="postgresql://user:pass@ep-demo-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require")
    assert s2.DATABASE_URL.startswith("postgresql+psycopg://")

    s3 = Settings(DATABASE_URL="postgresql+psycopg://user:pass@ep-demo-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require")
    assert s3.DATABASE_URL.startswith("postgresql+psycopg://")

    s_sqlite = Settings(DATABASE_URL="sqlite:///./accessibility_evaluator.db")
    assert s_sqlite.DATABASE_URL.startswith("sqlite:///")


def test_serverless_db_backed_scan_progress_across_instances():
    job_id = f"test-serverless-{uuid.uuid4().hex[:10]}"
    writer = ScanProgressTracker(force_db=True)
    reader = ScanProgressTracker(force_db=True)

    writer.start(job_id, "https://example.org")
    writer.update(job_id, "running_axe", "Executing axe-core checks")

    # Separate instance with empty in-memory dict must still read live stage from DB
    state = reader.get(job_id)
    assert state is not None
    assert state["job_id"] == job_id
    assert state["stage"] == "running_axe"
    assert "initializing_browser" in state["completed_stages"]
    assert "loading_webpage" in state["completed_stages"]

    writer.update(job_id, "completed", "Done")
    done_state = reader.get(job_id)
    assert done_state["status"] == "completed"

    # Clean up test row from local SQLite
    from app.db.database import SessionLocal
    from app.db.models import ScanJob

    db = SessionLocal()
    try:
        db.query(ScanJob).filter(ScanJob.job_id == job_id).delete()
        db.commit()
    finally:
        db.close()
