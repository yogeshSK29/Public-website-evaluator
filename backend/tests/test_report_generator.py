"""
Unit tests for ReportLab XML/HTML escaping and PDF Report Generation service.
Verifies special characters (<, >, &, ", ', raw HTML snippets) in titles,
descriptions, snippets, and AI recommendations.
"""
import io
import html
import pytest
from datetime import datetime, timezone
from xml.sax.saxutils import escape as xml_escape

from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import Paragraph
from app.services.report_generator import generate_pdf_report


def clean_xml_for_reportlab(text: str) -> str:
    """
    Safely escapes arbitrary text for ReportLab Paragraphs.
    Converts &, <, >, ", ' to XML entities so ReportLab's paraparser
    never raises an ExpatError or XML syntax error.
    """
    if text is None:
        return ""
    # Use standard xml_escape with quotes dictionary
    return xml_escape(str(text), entities={'"': '&quot;', "'": '&apos;'})


def test_reportlab_paragraph_special_characters():
    """Verify that ReportLab Paragraph parses &, <, >, quotes cleanly when escaped."""
    styles = getSampleStyleSheet()
    normal = styles["Normal"]

    raw_snippets = [
        '<input type="password" name="user_secret" value="&foo=bar">',
        'Check for <meta http-equiv="refresh" content="360"> tags & attributes',
        '5 > 3 & 2 < 4 "quotes" and \'single quotes\'',
        'div.className > ul > li:first-child[data-role="banner"]',
        '<code>alert("XSS & Accessibility <test>");</code>',
    ]

    for snippet in raw_snippets:
        escaped = clean_xml_for_reportlab(snippet)
        # Creating a Paragraph must not raise ValueError or ExpatError
        p = Paragraph(f"<b>Snippet:</b> {escaped}", normal)
        assert p is not None
        # Verify the paragraph can wrap and calculate dimensions
        w, h = p.wrap(400, 800)
        assert w > 0
        assert h > 0


def test_pdf_report_generation_with_html_code_in_violations():
    """Verify that generate_pdf_report creates a valid, non-empty PDF even with complex HTML."""
    # Create a mock Scan model structure
    class MockWebsite:
        url = "https://public-portal.example.gov/form?step=1&lang=en"
        domain = "public-portal.example.gov"

    class MockAIRecommendation:
        source = "gemini_ai"
        explanation = "The <input type=\"text\"> lacks an accessible <label for=\"...\"> & aria-labelledby."
        user_impact = "Blind users navigating via screen readers hear 'unlabeled edit text & button'."
        suggested_solution = "Add <label for=\"id\">Email & Address</label> and set required='true'."
        corrected_code = '<label for="email">Email & Details:</label>\n<input type="email" id="email" required>'
        verification_steps = "1. Open DevTools & inspect <input>\n2. Verify accessible name in Accessibility Tree"

    class MockViolation:
        rule_id = "label"
        title = "Form <input> elements must have <label> tags & valid accessible names"
        description = "Ensure every form element has <label> or aria-label; e.g. <input type='text' id='name'>"
        impact = "critical"
        wcag_criteria = "WCAG 2.2 Level A (1.3.1, 4.1.2)"
        affected_element = "form#login > div.row > input[name=\"username\"][data-test='user&pass']"
        html_snippet = '<input type="text" name="username" class="input-lg" placeholder="Enter <Name> & \'ID\'">'
        severity = "critical"
        ai_recommendation = MockAIRecommendation()

    class MockScan:
        id = 999
        website = MockWebsite()
        accessibility_score = 72.5
        total_violations = 1
        critical_count = 1
        serious_count = 0
        moderate_count = 0
        minor_count = 0
        passed_count = 15
        created_at = datetime.now(timezone.utc)
        violations = [MockViolation()]

    # Generate PDF
    pdf_buffer = generate_pdf_report(MockScan())

    assert isinstance(pdf_buffer, io.BytesIO)
    pdf_bytes = pdf_buffer.getvalue()
    assert len(pdf_bytes) > 1000  # Multi-kilobyte valid PDF
    assert pdf_bytes.startswith(b"%PDF-")  # Valid PDF header


def test_api_analytics_endpoint():
    """Verify that get_evaluation_analytics returns valid statistics."""
    from app.api.routes import get_evaluation_analytics
    from app.db.database import SessionLocal

    db = SessionLocal()
    try:
        data = get_evaluation_analytics(db=db)
        assert "total_scans" in data
        assert "average_score" in data
        assert "score_tiers" in data
        assert "recent_trend" in data
        assert "top_violated_rules" in data
    finally:
        db.close()


def test_api_pdf_download_404_on_invalid_id():
    """Verify that downloading PDF for nonexistent scan ID raises HTTPException 404."""
    from app.api.routes import download_pdf_report
    from app.db.database import SessionLocal
    from fastapi import HTTPException

    db = SessionLocal()
    try:
        with pytest.raises(HTTPException) as exc_info:
            download_pdf_report(scan_id=99999999, db=db)
        assert exc_info.value.status_code == 404
    finally:
        db.close()


