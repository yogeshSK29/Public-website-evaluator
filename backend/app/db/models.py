"""
SQLAlchemy ORM models definition for Digital Accessibility Evaluator.
Includes models for Website, Scan, Violation, and AIRecommendation.
"""
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Text, Boolean
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from app.db.database import Base


class Website(Base):
    __tablename__ = "websites"

    id = Column(Integer, primary_key=True, index=True)
    url = Column(String(1024), nullable=False, unique=True, index=True)
    domain = Column(String(255), nullable=False, index=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    scans = relationship("Scan", back_populates="website", cascade="all, delete-orphan")


class Scan(Base):
    __tablename__ = "scans"

    id = Column(Integer, primary_key=True, index=True)
    website_id = Column(Integer, ForeignKey("websites.id"), nullable=False)
    accessibility_score = Column(Float, nullable=False, default=0.0)
    total_violations = Column(Integer, default=0)
    critical_count = Column(Integer, default=0)
    serious_count = Column(Integer, default=0)
    moderate_count = Column(Integer, default=0)
    minor_count = Column(Integer, default=0)
    passed_count = Column(Integer, default=0)
    scan_status = Column(String(50), default="pending")  # pending, completed, failed
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    website = relationship("Website", back_populates="scans")
    violations = relationship("Violation", back_populates="scan", cascade="all, delete-orphan")


class Violation(Base):
    __tablename__ = "violations"

    id = Column(Integer, primary_key=True, index=True)
    scan_id = Column(Integer, ForeignKey("scans.id"), nullable=False)
    rule_id = Column(String(100), nullable=False, index=True)
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=False)
    impact = Column(String(50), nullable=False)  # critical, serious, moderate, minor
    wcag_criteria = Column(String(255), nullable=True)
    affected_element = Column(Text, nullable=True)
    html_snippet = Column(Text, nullable=True)
    help_url = Column(String(1024), nullable=True)
    severity = Column(String(50), nullable=False)

    scan = relationship("Scan", back_populates="violations")
    ai_recommendation = relationship("AIRecommendation", back_populates="violation", uselist=False, cascade="all, delete-orphan")


class AIRecommendation(Base):
    __tablename__ = "ai_recommendations"

    id = Column(Integer, primary_key=True, index=True)
    violation_id = Column(Integer, ForeignKey("violations.id"), nullable=False, unique=True)
    source = Column(String(50), default="gemini_ai")
    explanation = Column(Text, nullable=False)
    user_impact = Column(Text, nullable=True)
    suggested_solution = Column(Text, nullable=False)
    corrected_code = Column(Text, nullable=True)
    verification_steps = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    violation = relationship("Violation", back_populates="ai_recommendation")


class ScanJob(Base):
    """Lightweight scan progress record enabling cross-instance polling on serverless (Vercel)."""
    __tablename__ = "scan_jobs"

    job_id = Column(String(128), primary_key=True, index=True)
    url = Column(String(1024), nullable=False)
    stage = Column(String(64), nullable=False, default="initializing_browser")
    completed_stages_json = Column(Text, nullable=False, default="[]")
    status = Column(String(32), nullable=False, default="running")
    detail = Column(Text, nullable=True)
    ai_slow = Column(Boolean, nullable=False, default=False)
    error = Column(Text, nullable=True)
    timings_json = Column(Text, nullable=False, default="{}")
    started_at = Column(Float, nullable=False)
    updated_at = Column(Float, nullable=False)
