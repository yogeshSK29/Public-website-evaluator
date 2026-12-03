from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional, Dict, Any
from datetime import datetime


class ScanRequest(BaseModel):
    url: str = Field(..., description="Public website URL to audit for accessibility")
    wcag_level: str = Field("AA", description="Target WCAG level: 'A' or 'AA'")
    job_id: Optional[str] = Field(None, description="Optional client job ID for live progress polling")


class AIRecommendationResponse(BaseModel):
    id: Optional[int] = None
    violation_id: int
    source: str = "gemini_ai"
    explanation: str
    user_impact: Optional[str] = None
    suggested_solution: str
    corrected_code: Optional[str] = None
    verification_steps: Optional[str] = None
    note: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class ViolationResponse(BaseModel):
    id: Optional[int] = None
    rule_id: str
    title: str
    description: str
    impact: str
    wcag_criteria: Optional[str] = None
    affected_element: Optional[str] = None
    html_snippet: Optional[str] = None
    help_url: Optional[str] = None
    severity: str
    ai_recommendation: Optional[AIRecommendationResponse] = None

    model_config = ConfigDict(from_attributes=True)


class ScanResponse(BaseModel):
    id: int
    url: str
    domain: str
    accessibility_score: float
    total_violations: int
    critical_count: int
    serious_count: int
    moderate_count: int
    minor_count: int
    passed_count: int
    scan_status: str
    error_message: Optional[str] = None
    ai_status: Optional[str] = None
    created_at: datetime
    violations: List[ViolationResponse] = []
    scan_timings: Optional[Dict[str, Any]] = None

    model_config = ConfigDict(from_attributes=True)


class ScanSummaryResponse(BaseModel):
    id: int
    url: str
    domain: str
    accessibility_score: float
    total_violations: int
    critical_count: int
    serious_count: int
    moderate_count: int
    minor_count: int
    passed_count: int
    scan_status: str
    error_message: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
