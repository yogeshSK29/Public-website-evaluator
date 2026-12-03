from app.main import root
from app.api.routes import health_check
from app.db.database import SessionLocal


def test_root_endpoint():
    result = root()
    assert "Digital Accessibility Evaluator" in result["message"]
    assert result["version"] == "1.0.0"
    assert result["health_check"] == "/api/health"


def test_health_check_endpoint():
    db = SessionLocal()
    try:
        health = health_check(db=db)
        assert health.status == "healthy"
        assert health.database_connected is True
        assert health.project == "Digital Accessibility Evaluator"
        assert health.environment == "development"
        assert "private_ips_blocked" in health.details
    finally:
        db.close()
