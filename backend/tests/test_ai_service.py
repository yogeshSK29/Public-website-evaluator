"""
Unit tests for Google Gemini AI Integration & WCAG Fallback Service.
Covers:
1. Snippet sanitization (stripping passwords & sensitive fields).
2. Curated WCAG fallback engine for known rules (e.g. meta-refresh, color-contrast).
3. Graceful handling of unconfigured / missing API keys.
4. Parsing valid Gemini JSON responses.
5. Handling malformed Gemini responses.
6. Handling invalid API keys (mocked authentication exception).
7. Handling quota / 429 rate limit errors (mocked quota exception).
8. Handling request timeouts (mocked timeout exception).
"""
import pytest
from unittest.mock import patch, MagicMock
from app.services.ai_service import (
    sanitize_snippet,
    generate_fallback_recommendation,
    parse_gemini_response,
    generate_recommendation_for_violation,
    generate_batch_recommendations,
)


def test_sanitize_snippet_removes_sensitive_data():
    raw_html = '<input type="password" name="pwd" value="SecretPassword123">'
    sanitized = sanitize_snippet(raw_html)
    assert "SecretPassword123" not in sanitized
    assert "[REDACTED]" in sanitized


def test_fallback_meta_refresh_curated_guidance():
    rec = generate_fallback_recommendation(
        rule_id="meta-refresh",
        title="Delayed refresh under 20 hours must not be used",
        description="Ensure <meta http-equiv='refresh'> is not used",
        snippet="<meta http-equiv='refresh' content='360'>"
    )
    assert rec["source"] == "curated_wcag_knowledge_base"
    assert "meta" in rec["explanation"].lower() or "refresh" in rec["explanation"].lower()
    assert "user_impact" in rec
    assert "suggested_solution" in rec
    assert "corrected_code" in rec
    assert "verification_steps" in rec


def test_fallback_unknown_rule_generic_structure():
    rec = generate_fallback_recommendation(
        rule_id="custom-aria-widget-rule",
        title="Custom widget lacks accessible role",
        description="Provide role='button'",
        snippet="<div onclick='submit()'>Submit</div>"
    )
    assert rec["source"] == "curated_wcag_knowledge_base"
    assert "custom-aria-widget-rule" in rec["explanation"]
    assert "user_impact" in rec
    assert "suggested_solution" in rec


def test_parse_gemini_response_valid_json():
    mock_json = """{
        "explanation": "Image lacks an alt attribute.",
        "user_impact": "Screen reader users cannot identify image content.",
        "suggested_solution": "Add an alt attribute describing the image.",
        "corrected_code": "<img src='logo.png' alt='Company Logo'>",
        "verification_steps": "Inspect element and verify alt attribute."
    }"""
    parsed = parse_gemini_response(mock_json, "Default Title", "Default Desc", "<img src='logo.png'>")
    assert parsed is not None
    assert parsed["source"] == "gemini_ai"
    assert parsed["explanation"] == "Image lacks an alt attribute."
    assert parsed["corrected_code"] == "<img src='logo.png' alt='Company Logo'>"


def test_parse_gemini_response_with_markdown_fences():
    mock_markdown = """```json
    {
        "explanation": "Heading levels are skipped.",
        "user_impact": "Confuses screen reader hierarchy.",
        "suggested_solution": "Use h2 instead of h3 after h1.",
        "corrected_code": "<h2>Proper Subtitle</h2>",
        "verification_steps": "Check heading order in Accessibility Tree."
    }
    ```"""
    parsed = parse_gemini_response(mock_markdown, "Default Title", "Default Desc", "<h3>Title</h3>")
    assert parsed is not None
    assert parsed["source"] == "gemini_ai"
    assert parsed["explanation"] == "Heading levels are skipped."


def test_generate_recommendation_graceful_without_key():
    """Unconfigured key should immediately return curated fallback with advisory note."""
    rec = generate_recommendation_for_violation(
        rule_id="color-contrast",
        title="Elements must meet minimum color contrast ratio thresholds",
        description="Ensure text has contrast ratio of at least 4.5:1",
        impact="serious",
        wcag_criteria="WCAG2AA, WCAG143",
        affected_element=".nav-link",
        html_snippet="<a href='#' class='nav-link' style='color: #ccc; background: #fff;'>Home</a>",
        override_api_key=""
    )
    assert rec is not None
    assert rec["source"] == "curated_wcag_knowledge_base"
    assert "note" in rec
    assert "GEMINI_API_KEY" in rec["note"]


def test_generate_recommendation_live_success_mock():
    """Valid Gemini API call returning well-formed remediation."""
    mock_reply = """{
        "explanation": "The button lacks accessible text.",
        "user_impact": "Screen readers announce 'unlabeled button'.",
        "suggested_solution": "Add aria-label or visible text.",
        "corrected_code": "<button aria-label='Close dialog'>X</button>",
        "verification_steps": "Verify accessible name in DevTools."
    }"""
    with patch("app.services.ai_service._call_gemini_api", return_value=mock_reply):
        rec = generate_recommendation_for_violation(
            rule_id="button-name",
            title="Buttons must have discernible text",
            description="Ensure buttons have accessible names",
            impact="critical",
            html_snippet="<button class='btn-close'></button>",
            override_api_key="valid-test-key-mock"
        )
        assert rec["source"] == "gemini_ai"
        assert rec["explanation"] == "The button lacks accessible text."
        assert rec["corrected_code"] == "<button aria-label='Close dialog'>X</button>"


def test_generate_recommendation_invalid_api_key_mock():
    """Invalid API key error should catch gracefully and note authentication failure."""
    with patch("app.services.ai_service._call_gemini_api", side_effect=Exception("API_KEY_INVALID: 400 Bad Request")):
        rec = generate_recommendation_for_violation(
            rule_id="meta-refresh",
            title="Delayed refresh must not be used",
            description="Remove meta refresh",
            impact="critical",
            override_api_key="invalid-bogus-key"
        )
        assert rec["source"] == "curated_wcag_knowledge_base"
        assert "authentication rejected" in rec["note"].lower()


def test_generate_recommendation_quota_exceeded_mock():
    """Quota or 429 rate limit error should catch gracefully and note quota limit."""
    with patch("app.services.ai_service._call_gemini_api", side_effect=Exception("429 ResourceExhausted: Quota exceeded")):
        rec = generate_recommendation_for_violation(
            rule_id="meta-refresh",
            title="Delayed refresh must not be used",
            description="Remove meta refresh",
            impact="critical",
            override_api_key="valid-key-with-exhausted-quota"
        )
        assert rec["source"] == "curated_wcag_knowledge_base"
        assert "quota" in rec["note"].lower() or "rate limit" in rec["note"].lower()


def test_generate_recommendation_timeout_mock():
    """API request timeout should catch gracefully and note timeout."""
    with patch("app.services.ai_service._call_gemini_api", side_effect=TimeoutError("Request deadline exceeded (timeout)")):
        rec = generate_recommendation_for_violation(
            rule_id="meta-refresh",
            title="Delayed refresh must not be used",
            description="Remove meta refresh",
            impact="critical",
            override_api_key="valid-key-slow-network"
        )
        assert rec["source"] == "curated_wcag_knowledge_base"
        assert "timed out" in rec["note"].lower()


def test_batch_recommendations_graceful_without_key():
    """Batch generation without API key immediately provides curated fallback for all unique rules."""
    violations = [
        {"rule_id": "color-contrast", "title": "Contrast issue", "severity": "serious", "impact": "serious", "html_snippet": "<span>Text</span>"},
        {"rule_id": "image-alt", "title": "Missing alt", "severity": "critical", "impact": "critical", "html_snippet": "<img>"},
        {"rule_id": "color-contrast", "title": "Another contrast", "severity": "moderate", "impact": "moderate", "html_snippet": "<p>P</p>"},
    ]
    recs = generate_batch_recommendations(violations, override_api_key="")
    assert len(recs) == 2  # Deduplicated into 2 unique rules
    assert "color-contrast" in recs
    assert "image-alt" in recs
    assert recs["color-contrast"]["source"] == "curated_wcag_knowledge_base"
    assert recs["image-alt"]["source"] == "curated_wcag_knowledge_base"


def test_batch_recommendations_live_success_mock():
    """Mocked batch Gemini response returning JSON keyed by rule_id."""
    mock_batch_reply = """{
        "button-name": {
            "explanation": "Button has no accessible name.",
            "user_impact": "Screen reader users cannot identify the button function.",
            "suggested_solution": "Add an aria-label or visible text.",
            "corrected_code": "<button aria-label='Submit'>Go</button>",
            "verification_steps": "Check accessibility tree."
        },
        "color-contrast": {
            "explanation": "Text color does not contrast sufficiently.",
            "user_impact": "Users with low vision cannot read the text.",
            "suggested_solution": "Increase text darkness.",
            "corrected_code": "color: #111111;",
            "verification_steps": "Check contrast with DevTools."
        }
    }"""
    violations = [
        {"rule_id": "button-name", "title": "Button name", "severity": "critical", "impact": "critical", "html_snippet": "<button></button>"},
        {"rule_id": "color-contrast", "title": "Contrast", "severity": "serious", "impact": "serious", "html_snippet": "<a>Link</a>"},
    ]
    with patch("app.services.ai_service._call_gemini_api", return_value=mock_batch_reply):
        recs = generate_batch_recommendations(violations, override_api_key="valid-mock-key")
        assert "button-name" in recs
        assert "color-contrast" in recs
        assert recs["button-name"]["source"] == "gemini_ai"
        assert recs["button-name"]["explanation"] == "Button has no accessible name."
        assert recs["color-contrast"]["source"] == "gemini_ai"
        assert recs["color-contrast"]["explanation"] == "Text color does not contrast sufficiently."


def test_batch_recommendations_failure_fallback():
    """If Gemini fails or times out during batch, all rules retain valid curated fallback."""
    violations = [
        {"rule_id": "meta-refresh", "title": "Meta refresh", "severity": "critical", "impact": "critical", "html_snippet": "<meta>"},
    ]
    with patch("app.services.ai_service._call_gemini_api", side_effect=TimeoutError("Request deadline exceeded")):
        recs = generate_batch_recommendations(violations, override_api_key="valid-mock-key")
        assert "meta-refresh" in recs
        assert recs["meta-refresh"]["source"] == "curated_wcag_knowledge_base"

