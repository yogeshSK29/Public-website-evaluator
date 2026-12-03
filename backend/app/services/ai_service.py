"""
AI Remediation Service for AccessPulse - Digital Accessibility Evaluator.
Powered by the official Google GenAI SDK (google-genai) with backward-compatibility,
strict snippet sanitization, rule-level recommendation caching, circuit-breaker cooldown,
and comprehensive curated WCAG 2.2 expert fallback guidance.
"""
import json
import logging
import re
import time
import threading
from typing import Dict, Any, Optional, List, Tuple

# Supported official Google GenAI SDK
try:
    from google import genai
    from google.genai import types as genai_types
    HAS_NEW_GENAI = True
except ImportError:
    HAS_NEW_GENAI = False

# Legacy SDK fallback (only attempted if google-genai is not installed)
if not HAS_NEW_GENAI:
    try:
        import google.generativeai as legacy_genai
        HAS_LEGACY_GENAI = True
    except ImportError:
        HAS_LEGACY_GENAI = False
else:
    HAS_LEGACY_GENAI = False

from app.core.config import settings

logger = logging.getLogger("accessibility_evaluator.ai")

# In-memory cache for Gemini-generated recommendations keyed by (rule_id, wcag_criteria)
_CACHE_LOCK = threading.Lock()
_RULE_REC_CACHE: Dict[Tuple[str, str], Tuple[float, Dict[str, Any]]] = {}
_CACHE_TTL_SECONDS = 1800  # 30 minutes

# Circuit breaker cooldown to avoid repeated stalling when Gemini quota/service is unavailable
_AI_COOLDOWN_UNTIL: float = 0.0
_AI_COOLDOWN_REASON: str = ""

# Comprehensive curated fallback remediation knowledge base for common WCAG 2.2 violations
WCAG_FALLBACK_RECOMMENDATIONS = {
    "meta-refresh": {
        "explanation": "The webpage uses a <meta http-equiv=\"refresh\"> tag to automatically reload or redirect the page after a short delay.",
        "user_impact": "Disorients screen reader users and users with cognitive or motor disabilities who need more time to read, interact, or complete tasks on the page.",
        "suggested_solution": "Remove the automatic <meta http-equiv=\"refresh\"> tag from the <head> section. If refreshing is required, provide an explicit user control (such as a 'Refresh page' button) or extend the delay to at least 20 hours.",
        "corrected_code": "<!-- Remove from <head>: -->\n<!-- <meta http-equiv=\"refresh\" content=\"360\"> -->\n\n<!-- Instead, provide user-triggered refresh: -->\n<button type=\"button\" onclick=\"window.location.reload()\" class=\"btn-refresh\">\n  Check for page updates\n</button>",
        "verification_steps": "1. Inspect the <head> element in browser DevTools.\n2. Confirm no <meta http-equiv=\"refresh\"> tag exists.\n3. Verify the page does not reload automatically without user action.",
    },
    "color-contrast": {
        "explanation": "Text color does not have sufficient contrast against its background color.",
        "user_impact": "Users with low vision, color blindness, or those viewing screens in bright sunlight cannot comfortably read the text.",
        "suggested_solution": "Increase the contrast ratio between text and background to at least 4.5:1 for normal text and 3:1 for large text (18pt+ or 14pt+ bold).",
        "corrected_code": "/* Before (low contrast): */\n.text-element { color: #94a3b8; background-color: #ffffff; } /* 2.5:1 ratio */\n\n/* After (WCAG AA compliant): */\n.text-element { color: #334155; background-color: #ffffff; } /* 7.1:1 ratio */",
        "verification_steps": "1. Inspect element in DevTools color picker.\n2. Verify the contrast ratio is at least 4.5:1 for standard text.\n3. Test using a high-contrast simulator.",
    },
    "image-alt": {
        "explanation": "An image is missing an 'alt' attribute, leaving screen readers unable to convey its meaning.",
        "user_impact": "Blind and visually impaired users navigating via screen readers will hear the image filename or nothing at all.",
        "suggested_solution": "Add an alt attribute describing the image content. For decorative images, use alt=\"\" so screen readers ignore them.",
        "corrected_code": "<!-- Informative image: -->\n<img src=\"chart.png\" alt=\"Quarterly digital accessibility compliance scores\">\n\n<!-- Decorative image: -->\n<img src=\"divider.svg\" alt=\"\" role=\"presentation\">",
        "verification_steps": "1. Check image tags for alt attributes.\n2. Run a screen reader to verify the description is announced clearly.",
    },
    "label": {
        "explanation": "A form input field does not have an associated <label> element or accessible name.",
        "user_impact": "Screen reader users cannot determine the expected input when focusing on the form field.",
        "suggested_solution": "Pair every form control with an explicit <label for=\"id\"> or add an aria-label attribute.",
        "corrected_code": "<!-- Explicit label binding: -->\n<label for=\"user-email\">Email Address:</label>\n<input type=\"email\" id=\"user-email\" name=\"email\" required>",
        "verification_steps": "1. Click the text label and confirm the associated input receives focus.\n2. Verify the accessible name in browser accessibility inspector.",
    },
    "heading-order": {
        "explanation": "Heading levels are skipped or out of logical order (e.g., jumping from <h1> directly to <h3>).",
        "user_impact": "Screen reader users rely on headings to navigate content structure and will become confused by broken hierarchies.",
        "suggested_solution": "Structure headings sequentially without skipping levels (h1 -> h2 -> h3).",
        "corrected_code": "<!-- Structured heading hierarchy: -->\n<h1>Page Title</h1>\n  <h2>Major Section</h2>\n    <h3>Subsection Detail</h3>",
        "verification_steps": "1. Use DevTools Accessibility pane to inspect heading tree.\n2. Confirm heading levels increment without gaps.",
    },
    "link-name": {
        "explanation": "A link element lacks discernible text, so assistive technologies cannot announce where the link leads.",
        "user_impact": "Screen reader and voice-control users hear only 'link' with no destination context, making navigation difficult or impossible.",
        "suggested_solution": "Add meaningful visible link text, an alt attribute on nested images, or a descriptive aria-label attribute.",
        "corrected_code": "<!-- Icon-only link with accessible name: -->\n<a href=\"/profile\" aria-label=\"View user profile\">\n  <svg aria-hidden=\"true\" focusable=\"false\">...</svg>\n</a>",
        "verification_steps": "1. Inspect the link in browser DevTools Accessibility pane.\n2. Verify the computed Accessible Name clearly describes the destination.",
    },
    "button-name": {
        "explanation": "A button does not have discernible text or an accessible name.",
        "user_impact": "Screen reader users hear an unlabeled button and cannot tell what action activating it will perform.",
        "suggested_solution": "Provide visible text inside the <button> or add a clear aria-label for icon-only buttons, marking decorative icons with aria-hidden=\"true\".",
        "corrected_code": "<button type=\"button\" aria-label=\"Close modal dialog\">\n  <svg aria-hidden=\"true\" focusable=\"false\">...</svg>\n</button>",
        "verification_steps": "1. Focus the button with Tab and inspect its Accessible Name in DevTools.\n2. Confirm a screen reader announces the action clearly.",
    },
    "html-has-lang": {
        "explanation": "The <html> element is missing a valid lang attribute specifying the primary language of the page.",
        "user_impact": "Screen readers may pronounce content using the wrong language voice and phonetic rules.",
        "suggested_solution": "Add a valid BCP 47 language code (such as lang=\"en\") to the root <html> tag.",
        "corrected_code": "<!DOCTYPE html>\n<html lang=\"en\">\n  <head>...</head>\n</html>",
        "verification_steps": "1. Inspect the root <html> tag in DevTools Elements panel.\n2. Confirm lang is set to the primary document language.",
    },
    "document-title": {
        "explanation": "The document lacks a non-empty <title> element inside <head>.",
        "user_impact": "Screen reader users cannot immediately identify the page purpose when opening tabs or navigating between pages.",
        "suggested_solution": "Add a concise, unique <title> element describing the page topic inside <head>.",
        "corrected_code": "<head>\n  <title>Citizen Services Portal — Accessibility Guide</title>\n</head>",
        "verification_steps": "1. Check the browser tab label and inspect <head><title>.\n2. Confirm each page has a descriptive, unique title.",
    },
    "frame-title": {
        "explanation": "An <iframe> or <frame> element does not have an accessible title attribute.",
        "user_impact": "Screen reader users navigating frames cannot distinguish what embedded content each frame contains.",
        "suggested_solution": "Add a descriptive title attribute to every non-decorative <iframe>.",
        "corrected_code": "<iframe src=\"https://example.org/map\" title=\"Interactive clinic location map\"></iframe>",
        "verification_steps": "1. Inspect all <iframe> elements in DevTools.\n2. Confirm each has a unique, meaningful title attribute.",
    },
    "list": {
        "explanation": "A <ul> or <ol> list contains direct child elements other than <li>, <script>, or <template>.",
        "user_impact": "Screen readers may miscount list items or fail to announce list boundaries accurately.",
        "suggested_solution": "Ensure every direct child of <ul> and <ol> is a properly structured <li> element.",
        "corrected_code": "<ul>\n  <li>First item</li>\n  <li>Second item</li>\n</ul>",
        "verification_steps": "1. Inspect the <ul>/<ol> structure in DevTools.\n2. Confirm only <li> elements are direct children.",
    },
    "aria-required-attr": {
        "explanation": "An element with an explicit ARIA role is missing one or more required ARIA state or property attributes.",
        "user_impact": "Assistive technologies cannot convey the widget's current state (such as checked, expanded, or value) to users.",
        "suggested_solution": "Prefer native HTML elements when possible, or add all required ARIA attributes defined for the assigned role.",
        "corrected_code": "<div role=\"checkbox\" aria-checked=\"false\" tabindex=\"0\">Subscribe to alerts</div>",
        "verification_steps": "1. Check the element's role against WAI-ARIA specification requirements.\n2. Verify the state updates dynamically in the Accessibility Tree.",
    },
    "aria-allowed-attr": {
        "explanation": "An element uses an ARIA attribute that is not permitted for its semantic role.",
        "user_impact": "Screen readers may ignore the invalid attribute or announce contradictory widget behavior.",
        "suggested_solution": "Remove unsupported ARIA attributes or use an element/role that legitimately supports the attribute.",
        "corrected_code": "<!-- Use native button with supported aria-expanded instead of invalid attributes: -->\n<button type=\"button\" aria-expanded=\"false\" aria-controls=\"menu-panel\">Menu</button>",
        "verification_steps": "1. Inspect ARIA attributes on the element in DevTools.\n2. Re-run accessibility evaluation to confirm zero ARIA role conflicts.",
    },
    "aria-valid-attr": {
        "explanation": "An element contains a misspelled or non-existent ARIA attribute name.",
        "user_impact": "Assistive technologies silently ignore invalid ARIA attributes, stripping away intended accessible names or states.",
        "suggested_solution": "Correct the ARIA attribute spelling to match the WAI-ARIA specification.",
        "corrected_code": "<button type=\"button\" aria-label=\"Search site\">Search</button>",
        "verification_steps": "1. Inspect all aria-* attributes on the offending element.\n2. Verify valid naming and expected exposure in the Accessibility Tree.",
    },
    "target-size": {
        "explanation": "An interactive target (such as a link or button) is smaller than the WCAG 2.2 minimum 24x24 CSS pixel area without sufficient spacing.",
        "user_impact": "Users with motor impairments, tremors, or touch-screen devices may accidentally activate adjacent controls.",
        "suggested_solution": "Increase the interactive element's clickable hit area (padding/min-width/min-height) to at least 24x24px or provide adequate spacing.",
        "corrected_code": ".icon-link {\n  display: inline-flex;\n  align-items: center;\n  justify-content: center;\n  min-width: 24px;\n  min-height: 24px;\n  padding: 4px;\n}",
        "verification_steps": "1. Inspect the computed box dimensions in DevTools.\n2. Confirm target size is at least 24x24 CSS pixels.",
    },
    "select-name": {
        "explanation": "A <select> dropdown element does not have an accessible label.",
        "user_impact": "Screen reader users cannot determine what option they are choosing when focusing the dropdown.",
        "suggested_solution": "Associate a visible <label for=\"...\"> element or add an aria-label attribute to the <select>.",
        "corrected_code": "<label for=\"region-select\">Select Region</label>\n<select id=\"region-select\" name=\"region\">\n  <option value=\"north\">North</option>\n</select>",
        "verification_steps": "1. Click the label and verify focus moves to the dropdown.\n2. Confirm the accessible name appears in DevTools Accessibility panel.",
    },
    "nested-interactive": {
        "explanation": "An interactive control (such as a button or link) is nested inside another interactive control.",
        "user_impact": "Screen readers and keyboard users may be unable to reach or activate the inner control reliably.",
        "suggested_solution": "Separate interactive elements so they are siblings rather than nested inside one another.",
        "corrected_code": "<div class=\"card-actions\">\n  <a href=\"/article\">Read article</a>\n  <button type=\"button\">Bookmark</button>\n</div>",
        "verification_steps": "1. Navigate with the Tab key and verify each control receives focus independently.\n2. Confirm no <button> or <a> exists inside another interactive element.",
    },
    "bypass": {
        "explanation": "The page does not provide a mechanism (such as a 'Skip to main content' link or proper landmarks) to bypass repeated navigation blocks.",
        "user_impact": "Keyboard-only and screen reader users must tab through every navigation link on every page before reaching main content.",
        "suggested_solution": "Add a 'Skip to main content' anchor as the first focusable element on the page and wrap primary content in a <main> landmark.",
        "corrected_code": "<a href=\"#main-content\" class=\"skip-link\">Skip to main content</a>\n<main id=\"main-content\" tabindex=\"-1\">...</main>",
        "verification_steps": "1. Press Tab immediately after page load and verify the skip link becomes visible.\n2. Press Enter and confirm focus jumps to <main>.",
    },
}


def sanitize_snippet(snippet: Optional[str]) -> str:
    """Removes potential sensitive form values or passwords from snippets before AI processing."""
    if not snippet:
        return ""
    sanitized = re.sub(r'value=["\'][^"\']*["\']', 'value="[REDACTED]"', snippet, flags=re.IGNORECASE)
    sanitized = re.sub(r'password=["\'][^"\']*["\']', 'password="[REDACTED]"', sanitized, flags=re.IGNORECASE)
    return sanitized[:800]


def generate_fallback_recommendation(rule_id: str, title: str, description: str, snippet: str) -> Dict[str, Any]:
    """Generates structured fallback recommendations when Gemini API is unavailable or unconfigured."""
    norm_rule = rule_id.lower().strip()
    if norm_rule in WCAG_FALLBACK_RECOMMENDATIONS:
        data = WCAG_FALLBACK_RECOMMENDATIONS[norm_rule]
        return {
            "source": "curated_wcag_knowledge_base",
            "explanation": data["explanation"],
            "user_impact": data["user_impact"],
            "suggested_solution": data["suggested_solution"],
            "corrected_code": data["corrected_code"],
            "verification_steps": data["verification_steps"],
        }

    for key, data in WCAG_FALLBACK_RECOMMENDATIONS.items():
        if key in norm_rule:
            return {
                "source": "curated_wcag_knowledge_base",
                "explanation": data["explanation"],
                "user_impact": data["user_impact"],
                "suggested_solution": data["suggested_solution"],
                "corrected_code": data["corrected_code"],
                "verification_steps": data["verification_steps"],
            }

    return {
        "source": "curated_wcag_knowledge_base",
        "explanation": f"The webpage element fails accessibility rule '{rule_id}': {title}.",
        "user_impact": "Users navigating with assistive technologies (screen readers, speech recognition, or keyboard-only) face barriers perceiving or operating this element.",
        "suggested_solution": f"Review and modify the element markup according to WCAG 2.2 criteria: {description}.",
        "corrected_code": f"<!-- Ensure proper semantic attributes for {rule_id} -->\n" + (snippet if snippet else "<!-- See WCAG documentation for correct structure -->"),
        "verification_steps": "1. Inspect the element in the browser Accessibility Tree.\n2. Confirm WCAG 2.2 Level A/AA criteria pass in automated tests.",
    }


def _normalize_text(val: Any, default: str = "") -> str:
    """Normalizes response values (lists or strings) into clean multi-line text."""
    if val is None:
        return default
    if isinstance(val, list):
        items = []
        for i, item in enumerate(val):
            item_str = str(item).strip()
            if item_str.startswith(("-", "*", "•")) or (item_str[:2].rstrip(".").isdigit()):
                items.append(item_str)
            else:
                items.append(f"{i + 1}. {item_str}")
        return "\n".join(items)
    return str(val).strip()


def parse_gemini_response(text_resp: str, fallback_title: str, fallback_desc: str, clean_snippet: str) -> Optional[Dict[str, Any]]:
    """Helper to parse and validate structured JSON remediation from Gemini text output."""
    if not text_resp:
        return None

    clean_text = re.sub(r'^```(?:json)?\s*', '', text_resp.strip(), flags=re.MULTILINE)
    clean_text = re.sub(r'\s*```$', '', clean_text.strip(), flags=re.MULTILINE)

    json_match = re.search(r"\{.*\}", clean_text, re.DOTALL)
    if json_match:
        try:
            parsed = json.loads(json_match.group(0))
            return {
                "source": "gemini_ai",
                "explanation": _normalize_text(parsed.get("explanation"), fallback_title),
                "user_impact": _normalize_text(parsed.get("user_impact"), "Impairs assistive technology navigation."),
                "suggested_solution": _normalize_text(parsed.get("suggested_solution"), fallback_desc),
                "corrected_code": _normalize_text(parsed.get("corrected_code"), clean_snippet),
                "verification_steps": _normalize_text(parsed.get("verification_steps"), "Inspect element in browser accessibility tree."),
            }
        except json.JSONDecodeError:
            pass
    return None


def _is_in_cooldown() -> Tuple[bool, str]:
    with _CACHE_LOCK:
        if time.time() < _AI_COOLDOWN_UNTIL:
            return True, _AI_COOLDOWN_REASON
        return False, ""


def _set_cooldown(reason: str) -> None:
    global _AI_COOLDOWN_UNTIL, _AI_COOLDOWN_REASON
    cooldown_s = max(0, settings.AI_COOLDOWN_SECONDS)
    if cooldown_s <= 0:
        return
    with _CACHE_LOCK:
        _AI_COOLDOWN_UNTIL = time.time() + cooldown_s
        _AI_COOLDOWN_REASON = reason


def trigger_ai_cooldown(reason: str) -> None:
    """Activates temporary circuit-breaker cooldown so subsequent scans fall back immediately."""
    _set_cooldown(reason)


def reset_ai_state() -> None:
    """Clears in-memory cache and cooldown (useful for tests)."""
    global _AI_COOLDOWN_UNTIL, _AI_COOLDOWN_REASON
    with _CACHE_LOCK:
        _RULE_REC_CACHE.clear()
        _AI_COOLDOWN_UNTIL = 0.0
        _AI_COOLDOWN_REASON = ""


def _get_cached_rule(rule_id: str, wcag_criteria: str) -> Optional[Dict[str, Any]]:
    key = (rule_id.lower().strip(), (wcag_criteria or "").upper().strip())
    now = time.time()
    with _CACHE_LOCK:
        entry = _RULE_REC_CACHE.get(key)
        if entry and (now - entry[0]) < _CACHE_TTL_SECONDS:
            return dict(entry[1])
        if entry:
            del _RULE_REC_CACHE[key]
    return None


def _set_cached_rule(rule_id: str, wcag_criteria: str, rec: Dict[str, Any]) -> None:
    if rec.get("source") != "gemini_ai":
        return
    key = (rule_id.lower().strip(), (wcag_criteria or "").upper().strip())
    with _CACHE_LOCK:
        _RULE_REC_CACHE[key] = (time.time(), dict(rec))


def _call_gemini_api(api_key: str, prompt: str, model_name: str) -> str:
    """
    Dispatches call to Google GenAI SDK with a single attempt (no retry storm)
    and a valid server deadline (>= 10000ms required by the Gemini API).
    """
    if HAS_NEW_GENAI:
        # Google GenAI API requires manual server deadlines to be >= 10s (10000ms).
        # Setting attempts=1 prevents SDK exponential retry storms.
        http_opts = None
        try:
            http_opts = genai_types.HttpOptions(
                timeout=10000,
                retry_options=genai_types.HttpRetryOptions(attempts=1),
            )
        except Exception:
            pass

        client = genai.Client(api_key=api_key, http_options=http_opts) if http_opts else genai.Client(api_key=api_key)
        gen_config_kwargs: Dict[str, Any] = {
            "temperature": 0.2,
            "response_mime_type": "application/json",
        }
        try:
            gen_config_kwargs["thinking_config"] = genai_types.ThinkingConfig(thinking_budget=0)
        except Exception:
            pass
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=genai_types.GenerateContentConfig(**gen_config_kwargs),
        )
        return response.text or ""
    elif HAS_LEGACY_GENAI:
        legacy_genai.configure(api_key=api_key)
        model = legacy_genai.GenerativeModel(model_name)
        response = model.generate_content(prompt, request_options={"timeout": 10.0})
        return response.text or ""
    else:
        raise RuntimeError("No Google GenAI SDK package available.")


def generate_recommendation_for_violation(
    rule_id: str,
    title: str,
    description: str,
    impact: str,
    wcag_criteria: Optional[str] = None,
    affected_element: Optional[str] = None,
    html_snippet: Optional[str] = None,
    override_api_key: Optional[str] = None,
    bypass_cooldown: bool = True,
) -> Dict[str, Any]:
    """
    Generates actionable, plain-English remediation advice and corrected HTML code
    using Google Gemini AI. Falls back gracefully to curated WCAG knowledge base
    if the API key is not configured, invalid, rate-limited, or times out.
    """
    api_key = (override_api_key if override_api_key is not None else (settings.GEMINI_API_KEY or "")).strip()

    # 1. Unconfigured API Key: Gracefully fallback
    if not api_key or api_key == "your-gemini-api-key-here":
        logger.info(f"Gemini API key not configured. Using curated WCAG recommendation for '{rule_id}'.")
        rec = generate_fallback_recommendation(rule_id, title, description, html_snippet or "")
        rec["note"] = "Curated WCAG expert guidance displayed. To enable dynamic Gemini AI analysis, set GEMINI_API_KEY in backend/.env."
        return rec

    if override_api_key is None and not bypass_cooldown:
        in_cd, cd_reason = _is_in_cooldown()
        if in_cd:
            rec = generate_fallback_recommendation(rule_id, title, description, html_snippet or "")
            rec["note"] = cd_reason or "Gemini AI temporarily paused after a recent failure. Curated WCAG 2.2 guidance shown."
            return rec

    # 2. Call Google Gemini AI
    clean_snippet = sanitize_snippet(html_snippet)
    prompt = f"""You are a Principal Digital Accessibility Engineer and WCAG 2.2 specialist.
Analyze this web accessibility violation and provide a structured JSON response with beginner-friendly remediation.

VIOLATION DETAILS:
- Rule ID: {rule_id}
- Issue Title: {title}
- Impact: {impact}
- WCAG Success Criteria: {wcag_criteria or 'WCAG 2.2'}
- Target Element Selector: {affected_element or 'DOM Element'}
- Affected HTML Snippet:
```html
{clean_snippet}
```

REQUIREMENTS:
1. "explanation": Explain the issue in simple, beginner-friendly language without overly academic jargon.
2. "user_impact": Specifically explain which disabled users (e.g. screen reader users, keyboard navigators, low vision) are affected and how.
3. "suggested_solution": Concrete step-by-step guidance on how to fix this issue in HTML/CSS.
4. "corrected_code": Provide an exact, working HTML/CSS code snippet showing how the offending element should be rewritten properly.
5. "verification_steps": Provide 2-3 practical steps the developer can perform to verify the fix with browser tools or keyboard.

Return ONLY a valid JSON object with keys: "explanation", "user_impact", "suggested_solution", "corrected_code", "verification_steps". Do not include extra markdown prose outside the JSON.
"""

    try:
        text_resp = _call_gemini_api(api_key, prompt, settings.GEMINI_MODEL)
        parsed_data = parse_gemini_response(text_resp, title, description, clean_snippet)
        if parsed_data:
            if override_api_key is None:
                _set_cached_rule(rule_id, wcag_criteria or "", parsed_data)
            return parsed_data
        else:
            logger.warning(f"Gemini response could not be parsed as JSON for '{rule_id}'. Using curated fallback.")
            rec = generate_fallback_recommendation(rule_id, title, description, clean_snippet)
            rec["note"] = "Gemini response parsed using fallback schema."
            return rec

    except Exception as exc:
        err_msg = str(exc)
        logger.warning(f"Gemini AI generation unavailable for rule '{rule_id}' ({type(exc).__name__}: {err_msg}). Falling back gracefully.")
        rec = generate_fallback_recommendation(rule_id, title, description, html_snippet or "")

        lower_msg = err_msg.lower()
        if "quota" in lower_msg or "429" in err_msg or "resourceexhausted" in lower_msg:
            rec["note"] = "Gemini API rate limit or quota exceeded. Curated WCAG 2.2 expert guidance shown."
        elif "api_key" in lower_msg or "permission" in lower_msg or "unauthenticated" in lower_msg or "400" in err_msg or "invalid" in lower_msg:
            rec["note"] = "Gemini API authentication rejected (check backend/.env). Curated WCAG 2.2 expert guidance shown."
        elif "timeout" in lower_msg or "deadline" in lower_msg or "504" in err_msg:
            rec["note"] = "Gemini API request timed out. Curated WCAG 2.2 expert guidance shown."
        else:
            rec["note"] = f"AI service temporarily unavailable ({type(exc).__name__}). Curated WCAG 2.2 guidance shown."

        if override_api_key is None:
            _set_cooldown(rec["note"])
        return rec


def generate_batch_recommendations(
    violations: List[Dict[str, Any]],
    max_rules: int = 5,
    override_api_key: Optional[str] = None,
    bypass_cooldown: bool = False,
) -> Dict[str, Dict[str, Any]]:
    """
    Batches, deduplicates, and prioritizes violations by severity (critical > serious > moderate > minor).
    Uses cached Gemini recommendations when available, skips calls during temporary cooldown,
    and makes a single bounded Gemini AI request for remaining top unique rules.
    Always falls back gracefully to curated WCAG knowledge base on failure or timeout.
    """
    if not violations:
        return {}

    severity_weights = {"critical": 4, "serious": 3, "moderate": 2, "minor": 1}

    # 1. Deduplicate by rule_id and track highest severity + representative violation
    rules_map: Dict[str, Dict[str, Any]] = {}
    for v in violations:
        rule_id = v.get("rule_id", "unknown")
        severity = (v.get("severity") or v.get("impact") or "moderate").lower()
        weight = severity_weights.get(severity, 1)

        if rule_id not in rules_map:
            rules_map[rule_id] = {
                "rule_id": rule_id,
                "title": v.get("title", rule_id),
                "description": v.get("description", ""),
                "severity": severity,
                "weight": weight,
                "impact": v.get("impact", severity),
                "wcag_criteria": v.get("wcag_criteria", "WCAG 2.2"),
                "affected_element": v.get("affected_element", "DOM Element"),
                "html_snippet": sanitize_snippet(v.get("html_snippet"))[:400],
            }
        else:
            if weight > rules_map[rule_id]["weight"]:
                rules_map[rule_id]["weight"] = weight
                rules_map[rule_id]["severity"] = severity

    # 2. Sort unique rules by weight descending, prioritize critical/serious, take top max_rules
    sorted_rules = sorted(rules_map.values(), key=lambda r: r["weight"], reverse=True)[:max_rules]

    # Pre-populate all rules with curated fallback so we ALWAYS have complete recommendations
    recommendations: Dict[str, Dict[str, Any]] = {}
    uncached_rules: List[Dict[str, Any]] = []
    for r in sorted_rules:
        cached = _get_cached_rule(r["rule_id"], r["wcag_criteria"]) if override_api_key is None else None
        if cached:
            recommendations[r["rule_id"]] = cached
        else:
            recommendations[r["rule_id"]] = generate_fallback_recommendation(
                r["rule_id"], r["title"], r["description"], r["html_snippet"]
            )
            uncached_rules.append(r)

    if not uncached_rules:
        logger.info(f"Served {len(sorted_rules)} cached Gemini recommendations immediately.")
        return recommendations

    # 3. Check API key
    api_key = (override_api_key if override_api_key is not None else (settings.GEMINI_API_KEY or "")).strip()
    if not api_key or api_key == "your-gemini-api-key-here":
        logger.info(f"Gemini API key not configured. Using curated WCAG recommendations for {len(sorted_rules)} rules.")
        return recommendations

    # 4. Respect circuit-breaker cooldown (skipped in explicit refresh or unit tests with override_api_key)
    if override_api_key is None and not bypass_cooldown:
        in_cd, cd_reason = _is_in_cooldown()
        if in_cd:
            logger.info(f"Gemini AI in cooldown ({cd_reason}). Serving curated WCAG fallback immediately.")
            for r in uncached_rules:
                recommendations[r["rule_id"]]["note"] = cd_reason
            return recommendations

    # 5. Construct concise single batch prompt for uncached unique rules
    rule_summaries = []
    for r in uncached_rules:
        rule_summaries.append(
            f'- Rule "{r["rule_id"]}": {r["title"]} (Severity: {r["severity"]}). Element: {r["affected_element"]}. Code:\n```html\n{r["html_snippet"]}\n```'
        )
    rules_text = "\n\n".join(rule_summaries)

    prompt = f"""You are a Principal Digital Accessibility Engineer and WCAG 2.2 specialist.
Analyze these {len(uncached_rules)} accessibility violation rules and provide a structured JSON response with remediation for each rule.

VIOLATION RULES TO REMEDIATE:
{rules_text}

REQUIREMENTS:
Return a JSON object where each key is the EXACT rule ID (e.g. "{uncached_rules[0]['rule_id']}"), and each value is an object with:
1. "explanation": Simple, beginner-friendly explanation of why this rule fails.
2. "user_impact": How this affects disabled users (screen readers, keyboard-only, low vision).
3. "suggested_solution": Concrete step-by-step guidance on how to fix this in HTML/CSS.
4. "corrected_code": Exact working HTML/CSS snippet demonstrating the fix.
5. "verification_steps": 2-3 practical verification steps for developers.

Return ONLY a valid JSON object. Do not include extra markdown prose outside the JSON.
"""

    try:
        text_resp = _call_gemini_api(api_key, prompt, settings.GEMINI_MODEL)
        if text_resp:
            clean_text = re.sub(r'^```(?:json)?\s*', '', text_resp.strip(), flags=re.MULTILINE)
            clean_text = re.sub(r'\s*```$', '', clean_text.strip(), flags=re.MULTILINE)
            json_match = re.search(r"\{.*\}", clean_text, re.DOTALL)
            if json_match:
                parsed = json.loads(json_match.group(0))
                if isinstance(parsed, dict):
                    for r in uncached_rules:
                        rid = r["rule_id"]
                        if rid in parsed and isinstance(parsed[rid], dict):
                            rule_obj = parsed[rid]
                            rec_obj = {
                                "source": "gemini_ai",
                                "explanation": _normalize_text(rule_obj.get("explanation"), r["title"]),
                                "user_impact": _normalize_text(rule_obj.get("user_impact"), "Impairs assistive technology navigation."),
                                "suggested_solution": _normalize_text(rule_obj.get("suggested_solution"), r["description"]),
                                "corrected_code": _normalize_text(rule_obj.get("corrected_code"), r["html_snippet"]),
                                "verification_steps": _normalize_text(rule_obj.get("verification_steps"), "Inspect element in browser accessibility tree."),
                            }
                            recommendations[rid] = rec_obj
                            if override_api_key is None:
                                _set_cached_rule(rid, r["wcag_criteria"], rec_obj)
    except Exception as exc:
        err_msg = str(exc)
        logger.warning(f"Batch Gemini recommendation failed ({type(exc).__name__}: {err_msg}). Preserving curated fallback for all rules.")
        lower_msg = err_msg.lower()
        if "quota" in lower_msg or "429" in err_msg or "resourceexhausted" in lower_msg:
            note = "Gemini API quota or rate limit reached. Curated WCAG 2.2 guidance displayed."
        elif "timeout" in lower_msg or "deadline" in lower_msg or "504" in err_msg:
            note = "Gemini API timed out. Curated WCAG 2.2 guidance displayed."
        elif "api_key" in lower_msg or "permission" in lower_msg or "unauthenticated" in lower_msg or "400" in err_msg:
            note = "Gemini API rejected the request. Curated WCAG 2.2 guidance displayed."
        else:
            note = f"Gemini AI temporarily unavailable ({type(exc).__name__}). Curated WCAG 2.2 guidance displayed."
        if override_api_key is None:
            _set_cooldown(note)
        for r in uncached_rules:
            recommendations[r["rule_id"]]["note"] = note

    return recommendations
