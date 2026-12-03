import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.core.security import normalize_url
from app.db.database import SessionLocal
from app.db.models import Scan, Website, Violation, AIRecommendation
from datetime import datetime

client = TestClient(app)

def test_normalize_url():
    # Test trailing slash
    assert normalize_url("https://example.com/") == "https://example.com"
    
    # Test default ports
    assert normalize_url("https://example.com:443/page") == "https://example.com/page"
    assert normalize_url("http://example.com:80/page") == "http://example.com/page"
    assert normalize_url("http://example.com:8080/page") == "http://example.com:8080/page"
    
    # Test fragments removal
    assert normalize_url("https://example.com/page#section") == "https://example.com/page"
    
    # Test query param sorting
    assert normalize_url("https://example.com?b=2&a=1") == "https://example.com?a=1&b=2"
    
    # Test case insensitivity of scheme and host
    assert normalize_url("HTTPS://EXAMPLE.COM/Page") == "https://example.com/Page"

def test_analytics_includes_unique_websites():
    response = client.get("/api/analytics")
    assert response.status_code == 200
    data = response.json()
    assert "total_scans" in data
    assert "unique_websites" in data
    assert isinstance(data["unique_websites"], int)
    assert data["unique_websites"] <= data["total_scans"]

def test_delete_scan_cascade():
    # Insert a dummy scan to delete
    db = SessionLocal()
    try:
        site = Website(url="https://test-delete-example.org", domain="test-delete-example.org")
        db.add(site)
        db.commit()
        db.refresh(site)

        scan = Scan(
            website_id=site.id,
            scan_status="completed",
            accessibility_score=85.0,
            total_violations=1,
            critical_count=0,
            serious_count=0,
            moderate_count=1,
            minor_count=0,
            passed_count=10
        )
        db.add(scan)
        db.commit()
        db.refresh(scan)

        viol = Violation(
            scan_id=scan.id,
            rule_id="color-contrast",
            title="Elements must have sufficient color contrast",
            impact="moderate",
            severity="moderate",
            description="Low contrast text",
            help_url="https://dequeuniversity.com",
            affected_element="button.btn"
        )
        db.add(viol)
        db.commit()
        db.refresh(viol)

        rec = AIRecommendation(
            violation_id=viol.id,
            explanation="Contrast is too low",
            user_impact="Hard to read for low vision users",
            suggested_solution="Increase text contrast",
            corrected_code="color: #000;",
            verification_steps="Check with color contrast analyzer",
            source="curated_fallback"
        )
        db.add(rec)
        db.commit()
        scan_id = scan.id
    finally:
        db.close()

    # Call DELETE /api/scan/{scan_id}
    del_resp = client.delete(f"/api/scan/{scan_id}")
    assert del_resp.status_code == 200
    del_data = del_resp.json()
    assert del_data["status"] == "success"
    assert del_data["deleted_scan_id"] == scan_id

    # Verify scan is no longer in DB
    db = SessionLocal()
    try:
        assert db.query(Scan).filter(Scan.id == scan_id).first() is None
        assert db.query(Violation).filter(Violation.scan_id == scan_id).first() is None
    finally:
        db.close()

def test_delete_nonexistent_scan_returns_404():
    del_resp = client.delete("/api/scan/99999999")
    assert del_resp.status_code == 404
