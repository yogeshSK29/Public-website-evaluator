"""
Unit tests for scan performance optimizations, real-time stage progress tracking,
third-party ad/tracker filtering, and AI cooldown/caching fallback behavior.
"""
from unittest.mock import patch
from fastapi.testclient import TestClient

from app.main import app
from app.services.scan_progress import ScanProgressTracker
from app.services.scanner import _is_blocked_third_party
from app.services.ai_service import (
    generate_batch_recommendations,
    generate_fallback_recommendation,
    reset_ai_state,
    trigger_ai_cooldown,
)

client = TestClient(app)


def test_scan_progress_tracker_transitions():
    tracker = ScanProgressTracker()
    tracker.start("job-123", "https://example.org")

    s0 = tracker.get("job-123")
    assert s0 is not None
    assert s0["stage"] == "initializing_browser"
    assert s0["completed_stages"] == []
    assert s0["status"] == "running"

    tracker.update("job-123", "running_axe", "Executing axe-core")
    s1 = tracker.get("job-123")
    assert s1["stage"] == "running_axe"
    assert "initializing_browser" in s1["completed_stages"]
    assert "loading_webpage" in s1["completed_stages"]
    assert "preparing_analysis" in s1["completed_stages"]
    assert "running_axe" not in s1["completed_stages"]

    tracker.update("job-123", "generating_remediation", "AI slow", ai_slow=True)
    s2 = tracker.get("job-123")
    assert s2["ai_slow"] is True
    assert "saving_results" in s2["completed_stages"]

    tracker.update("job-123", "completed", "Done", ai_slow=False)
    s3 = tracker.get("job-123")
    assert s3["status"] == "completed"
    assert "completed" in s3["completed_stages"]


def test_scan_progress_endpoint_unknown_job():
    resp = client.get("/api/scan/progress/nonexistent-job-id")
    assert resp.status_code == 200
    data = resp.json()
    assert data["job_id"] == "nonexistent-job-id"
    assert data["status"] == "pending"


def test_third_party_blocker_preserves_first_party_assets():
    # Third-party trackers/ads must be blocked
    assert _is_blocked_third_party("https://www.google-analytics.com/analytics.js", "www.w3.org") is True
    assert _is_blocked_third_party("https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js", "www.bbc.com") is True
    assert _is_blocked_third_party("https://static.hotjar.com/c/hotjar.js", "digital.gov") is True

    # Target site's own assets & subdomains must NEVER be blocked
    assert _is_blocked_third_party("https://www.w3.org/WAI/assets/css/style.css", "www.w3.org") is False
    assert _is_blocked_third_party("https://cdn.w3.org/app.js", "w3.org") is False
    assert _is_blocked_third_party("https://www.wikipedia.org/portal/wikipedia.org/assets/img/logo.png", "www.wikipedia.org") is False


def test_expanded_curated_fallback_rules():
    for rule_id in ("link-name", "button-name", "html-has-lang", "document-title", "target-size", "bypass"):
        rec = generate_fallback_recommendation(rule_id, f"Rule {rule_id}", "Desc", "<div></div>")
        assert rec["source"] == "curated_wcag_knowledge_base"
        assert len(rec["explanation"]) > 20
        assert len(rec["corrected_code"]) > 10


def test_ai_cooldown_short_circuits_without_calling_gemini():
    reset_ai_state()
    trigger_ai_cooldown("Simulated Gemini timeout cooldown")
    violations = [
        {"rule_id": "image-alt", "title": "Images must have alt text", "severity": "critical", "impact": "critical", "html_snippet": "<img src='a.png'>"}
    ]
    with patch("app.services.ai_service._call_gemini_api") as mock_call:
        recs = generate_batch_recommendations(violations)
        mock_call.assert_not_called()
        assert recs["image-alt"]["source"] == "curated_wcag_knowledge_base"
        assert "cooldown" in recs["image-alt"].get("note", "").lower()
    reset_ai_state()


def test_cors_origins_env_parsing():
    from app.core.config import Settings

    s_csv = Settings(CORS_ORIGINS="https://accesspulse.vercel.app/, http://localhost:5173")
    assert s_csv.CORS_ORIGINS == ["https://accesspulse.vercel.app", "http://localhost:5173"]

    s_json = Settings(CORS_ORIGINS='["https://accesspulse.vercel.app", "http://127.0.0.1:5173"]')
    assert s_json.CORS_ORIGINS == ["https://accesspulse.vercel.app", "http://127.0.0.1:5173"]

    s_port = Settings(PORT=10000, HOST="0.0.0.0")
    assert s_port.PORT == 10000
    assert s_port.HOST == "0.0.0.0"
