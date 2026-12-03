import os
import atexit
import time
import asyncio
import logging
import traceback
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse
from typing import Dict, Any, List, Optional, Callable
import httpx
from app.core.security import is_safe_public_url
from app.core.config import settings

logger = logging.getLogger("accessibility_evaluator.scanner")

# Path to axe.min.js script (used by local Python Playwright runner)
AXE_PATH = os.path.join(os.path.dirname(__file__), "axe.min.js")
_AXE_SCRIPT_CACHE: Optional[str] = None

# Non-accessibility resource types that stall navigation or waste bandwidth
_BLOCKED_RESOURCE_TYPES = frozenset({"media", "websocket", "eventsource", "manifest"})

# Third-party ad, analytics, and tracker hosts unrelated to site WCAG accessibility
_BLOCKED_THIRD_PARTY_DOMAINS = (
    "doubleclick.net",
    "googlesyndication.com",
    "google-analytics.com",
    "googletagmanager.com",
    "googleadservices.com",
    "adservice.google.com",
    "connect.facebook.net",
    "facebook.com/tr",
    "hotjar.com",
    "clarity.ms",
    "amazon-adsystem.com",
    "taboola.com",
    "outbrain.com",
    "criteo.com",
    "criteo.net",
    "quantserve.com",
    "scorecardresearch.com",
    "newrelic.com",
    "nr-data.net",
    "segment.io",
    "segment.com",
    "mixpanel.com",
    "intercom.io",
    "cdn.heapanalytics.com",
    "adsrvr.org",
    "rubiconproject.com",
    "pubmatic.com",
    "openx.net",
    "casalemedia.com",
    "chartbeat.com",
    "chartbeat.net",
    "omtrdc.net",
    "2o7.net",
)


def _get_axe_script() -> str:
    """Loads and caches axe.min.js in memory once to avoid repeated disk reads."""
    global _AXE_SCRIPT_CACHE
    if _AXE_SCRIPT_CACHE is None:
        if not os.path.exists(AXE_PATH):
            raise FileNotFoundError(f"axe.min.js library not found at {AXE_PATH}")
        with open(AXE_PATH, "r", encoding="utf-8") as f:
            _AXE_SCRIPT_CACHE = f.read()
    return _AXE_SCRIPT_CACHE


def _is_blocked_third_party(req_url: str, target_host: str) -> bool:
    """Returns True if request URL belongs to a known third-party ad/analytics host."""
    try:
        req_host = (urlparse(req_url).hostname or "").lower()
        if not req_host or req_host == target_host or req_host.endswith(f".{target_host}"):
            return False
        for blocked in _BLOCKED_THIRD_PARTY_DOMAINS:
            if "/" in blocked:
                if blocked in req_url.lower():
                    return True
            elif req_host == blocked or req_host.endswith(f".{blocked}"):
                return True
    except Exception:
        return False
    return False


class _PlaywrightBrowserManager:
    """
    Manages a persistent, reusable Chromium instance bound to a single dedicated
    worker thread for local development. Playwright is lazy-imported so this module
    can run inside slim Vercel Python Functions (where Playwright is not installed).
    """

    def __init__(self) -> None:
        self._executor: Optional[ThreadPoolExecutor] = None
        self._playwright = None
        self._browser = None

    def _get_executor(self) -> ThreadPoolExecutor:
        if self._executor is None:
            self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="playwright-browser")
        return self._executor

    def ensure_browser(self):
        """Must ONLY be called on the dedicated Playwright worker thread."""
        if self._browser is not None:
            try:
                if self._browser.is_connected():
                    return self._browser
            except Exception:
                pass
            self._close_on_worker()

        from playwright.sync_api import sync_playwright

        logger.info("Launching reusable headless Chromium browser instance...")
        self._playwright = sync_playwright().start()
        self._browser = self._playwright.chromium.launch(
            headless=True,
            args=[
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-dev-shm-usage",
                "--disable-gpu",
                "--disable-background-networking",
                "--disable-default-apps",
                "--disable-extensions",
                "--disable-sync",
                "--disable-translate",
                "--no-first-run",
                "--mute-audio",
            ],
        )
        return self._browser

    def _close_on_worker(self) -> None:
        if self._browser is not None:
            try:
                self._browser.close()
            except Exception:
                pass
            self._browser = None
        if self._playwright is not None:
            try:
                self._playwright.stop()
            except Exception:
                pass
            self._playwright = None

    def submit(self, fn: Callable, *args, **kwargs):
        return self._get_executor().submit(fn, *args, **kwargs)

    def shutdown(self) -> None:
        if self._executor is not None:
            try:
                fut = self._executor.submit(self._close_on_worker)
                fut.result(timeout=5.0)
            except Exception:
                pass
            try:
                self._executor.shutdown(wait=False)
            except Exception:
                pass
            self._executor = None


_browser_manager = _PlaywrightBrowserManager()


def shutdown_browser_pool() -> None:
    """Cleanly terminates the shared Playwright Chromium browser on process shutdown."""
    _browser_manager.shutdown()


atexit.register(shutdown_browser_pool)


def calculate_score(critical: int, serious: int, moderate: int, minor: int, passed: int) -> float:
    """
    Transparent scoring mechanism based on WCAG violation severity weights:
    - Critical: 10 penalty points
    - Serious: 5 penalty points
    - Moderate: 2 penalty points
    - Minor: 1 penalty point
    Normalized between 0 and 100.
    """
    penalty = (critical * 10.0) + (serious * 5.0) + (moderate * 2.0) + (minor * 1.0)
    score = max(0.0, min(100.0, 100.0 - penalty))
    return round(score, 1)


def _normalize_runner_result(payload: Dict[str, Any], fallback_url: str) -> Dict[str, Any]:
    """
    Validates and normalizes JSON returned by the Vercel Node.js Chromium runner
    so its structure is 100% identical to local `_execute_sync_scan()`.
    """
    url = payload.get("url") or fallback_url
    domain = payload.get("domain") or urlparse(url).netloc
    critical = int(payload.get("critical_count", 0))
    serious = int(payload.get("serious_count", 0))
    moderate = int(payload.get("moderate_count", 0))
    minor = int(payload.get("minor_count", 0))
    passed = int(payload.get("passed_count", 0))

    raw_violations = payload.get("violations") or []
    normalized_violations: List[Dict[str, Any]] = []
    for v in raw_violations:
        impact = str(v.get("impact") or v.get("severity") or "minor").lower()
        normalized_violations.append({
            "rule_id": str(v.get("rule_id") or "unknown"),
            "title": str(v.get("title") or v.get("rule_id") or "Accessibility Violation"),
            "description": str(v.get("description") or ""),
            "impact": impact,
            "wcag_criteria": str(v.get("wcag_criteria") or "WCAG 2.2"),
            "affected_element": str(v.get("affected_element") or "Document DOM"),
            "html_snippet": str(v.get("html_snippet") or "")[:600],
            "help_url": str(v.get("help_url") or ""),
            "severity": str(v.get("severity") or impact).lower(),
        })

    score = calculate_score(critical, serious, moderate, minor, passed)
    timings = payload.get("timings") if isinstance(payload.get("timings"), dict) else {}

    return {
        "url": url,
        "domain": domain,
        "accessibility_score": score,
        "total_violations": len(normalized_violations),
        "critical_count": critical,
        "serious_count": serious,
        "moderate_count": moderate,
        "minor_count": minor,
        "passed_count": passed,
        "scan_status": str(payload.get("scan_status") or "completed"),
        "violations": normalized_violations,
        "timings": timings,
    }


def _resolve_node_runner_url(request_origin: Optional[str] = None) -> Optional[str]:
    """
    Determines whether to delegate scanning to the Vercel Node.js Chromium runner
    (`api/scan-runner.mjs`). Returns None in local dev so local Playwright is used.
    """
    explicit = (settings.SCAN_RUNNER_URL or "").strip()
    if explicit:
        return explicit

    if not os.environ.get("VERCEL"):
        return None

    if request_origin:
        return f"{request_origin.rstrip('/')}/api/scan-runner"

    vercel_host = (
        os.environ.get("VERCEL_PROJECT_PRODUCTION_URL")
        or os.environ.get("VERCEL_URL")
        or ""
    ).strip()
    if vercel_host:
        if not vercel_host.startswith(("http://", "https://")):
            vercel_host = f"https://{vercel_host}"
        return f"{vercel_host.rstrip('/')}/api/scan-runner"

    return None


async def _run_remote_node_scan(
    url: str,
    wcag_level: str,
    runner_url: str,
    progress_cb: Optional[Callable[[str, str], None]] = None,
) -> Dict[str, Any]:
    """
    Dispatches the headless Chromium + axe-core evaluation to the Vercel Node.js
    serverless runner (`api/scan-runner.mjs`) using @sparticuz/chromium.
    """
    def _emit(stage: str, detail: str) -> None:
        if progress_cb:
            try:
                progress_cb(stage, detail)
            except Exception:
                pass

    nav_timeout_ms = max(5, min(settings.NAVIGATION_TIMEOUT_SECONDS, settings.MAX_SCAN_TIMEOUT_SECONDS)) * 1000
    axe_timeout_ms = max(5, settings.AXE_TIMEOUT_SECONDS) * 1000
    hydration_wait_ms = max(150, min(settings.HYDRATION_WAIT_MS, 1000))
    total_http_timeout = max(30.0, (nav_timeout_ms + axe_timeout_ms) / 1000.0 + 15.0)

    headers = {"Content-Type": "application/json"}
    runner_secret = (settings.SCAN_RUNNER_SECRET or os.environ.get("SCAN_RUNNER_SECRET") or "").strip()
    if runner_secret:
        headers["X-AccessPulse-Runner-Token"] = runner_secret

    bypass_secret = (os.environ.get("VERCEL_AUTOMATION_BYPASS_SECRET") or "").strip()
    if bypass_secret:
        headers["x-vercel-protection-bypass"] = bypass_secret

    payload = {
        "url": url,
        "wcag_level": wcag_level,
        "nav_timeout_ms": nav_timeout_ms,
        "hydration_wait_ms": hydration_wait_ms,
        "axe_timeout_ms": axe_timeout_ms,
    }

    _emit("initializing_browser", "Dispatching headless Chromium audit to serverless runner...")
    logger.info(f"Dispatching scan for {url} to Node.js Chromium runner: {runner_url}")

    _emit("running_axe", f"Loading webpage and executing WCAG 2.2 Level {wcag_level.upper()} axe-core checks...")
    async with httpx.AsyncClient(timeout=total_http_timeout) as client:
        response = await client.post(runner_url, json=payload, headers=headers)

    if response.status_code != 200:
        try:
            err_detail = response.json().get("detail") or response.text[:300]
        except Exception:
            err_detail = response.text[:300]
        raise RuntimeError(f"Serverless browser runner failed (HTTP {response.status_code}): {err_detail}")

    _emit("processing_violations", "Structuring accessibility violations and calculating compliance score...")
    return _normalize_runner_result(response.json(), url)


def _execute_sync_scan(
    url: str,
    wcag_level: str = "AA",
    progress_cb: Optional[Callable[[str, str], None]] = None,
) -> Dict[str, Any]:
    """
    Synchronous worker executed on the dedicated Playwright browser thread (local dev).
    Reuses the warm Chromium process with an isolated BrowserContext per scan.
    """
    def _emit(stage: str, detail: str) -> None:
        if progress_cb:
            try:
                progress_cb(stage, detail)
            except Exception:
                pass

    t_total_start = time.perf_counter()
    axe_script = _get_axe_script()

    tags = ['wcag2a', 'wcag21a']
    if wcag_level.upper() == 'AA':
        tags.extend(['wcag2aa', 'wcag21aa', 'wcag22aa'])

    target_host = (urlparse(url).hostname or "").lower()
    nav_timeout_ms = max(5, min(settings.NAVIGATION_TIMEOUT_SECONDS, settings.MAX_SCAN_TIMEOUT_SECONDS)) * 1000
    axe_timeout_ms = max(5, settings.AXE_TIMEOUT_SECONDS) * 1000

    _emit("initializing_browser", "Preparing isolated Chromium browser context...")
    t_browser_start = time.perf_counter()
    browser = _browser_manager.ensure_browser()
    context = browser.new_context(
        viewport={"width": 1366, "height": 768},
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36 AccessPulse-Auditor/1.0",
        ignore_https_errors=False,
    )
    page = context.new_page()
    t_browser_init = time.perf_counter() - t_browser_start

    def _route_filter(route):
        try:
            req = route.request
            if req.resource_type in _BLOCKED_RESOURCE_TYPES:
                route.abort()
                return
            if _is_blocked_third_party(req.url, target_host):
                route.abort()
                return
            route.continue_()
        except Exception:
            pass

    page.route("**/*", _route_filter)

    try:
        _emit("loading_webpage", f"Navigating to {url} (timeout {nav_timeout_ms // 1000}s)...")
        logger.info(f"Navigating to {url} (timeout: {nav_timeout_ms // 1000}s)...")
        t_nav_start = time.perf_counter()
        try:
            page.goto(
                url,
                wait_until="domcontentloaded",
                timeout=nav_timeout_ms,
            )
        except Exception as nav_err:
            err_str = str(nav_err).lower()
            body_len = 0
            try:
                body_len = page.evaluate("() => document.body ? document.body.innerHTML.length : 0")
            except Exception:
                body_len = 0

            if "timeout" in err_str and body_len > 150:
                logger.warning(
                    f"Navigation timed out for {url}, but DOM contains {body_len} bytes. "
                    "Proceeding with accessibility audit."
                )
            else:
                raise nav_err
        t_nav = time.perf_counter() - t_nav_start

        _emit("preparing_analysis", "Waiting for page layout readiness and injecting axe-core...")
        t_ready_start = time.perf_counter()
        settle_ms = max(150, min(settings.HYDRATION_WAIT_MS, 1000))
        try:
            page.wait_for_load_state("load", timeout=settle_ms)
        except Exception:
            pass

        try:
            text_len = page.evaluate(
                "() => document.body && document.body.innerText ? document.body.innerText.trim().length : 0"
            )
            if text_len < 50:
                deadline = time.perf_counter() + 1.0
                while time.perf_counter() < deadline:
                    page.wait_for_timeout(150)
                    text_len = page.evaluate(
                        "() => document.body && document.body.innerText ? document.body.innerText.trim().length : 0"
                    )
                    if text_len >= 50:
                        break
        except Exception:
            pass

        page.evaluate(axe_script)
        t_ready = time.perf_counter() - t_ready_start

        _emit("running_axe", f"Evaluating DOM against WCAG 2.2 Level {wcag_level.upper()} rules...")
        logger.info(f"Executing axe.run() on {url} targeting tags: {tags}")
        t_axe_start = time.perf_counter()
        axe_results = page.evaluate(
            """([tags, timeoutMs]) => {
                return new Promise((resolve, reject) => {
                    const timer = setTimeout(() => {
                        reject(new Error(`axe-core evaluation timed out after ${timeoutMs / 1000}s`));
                    }, timeoutMs);
                    axe.run({
                        runOnly: {
                            type: 'tag',
                            values: tags
                        },
                        resultTypes: ['violations', 'passes']
                    }, (err, results) => {
                        clearTimeout(timer);
                        if (err) reject(err.message || String(err));
                        else resolve(results);
                    });
                });
            }""",
            [tags, axe_timeout_ms],
        )
        t_axe = time.perf_counter() - t_axe_start

    except Exception as exc:
        logger.error(f"Playwright scan error on {url}: {traceback.format_exc()}")
        raise RuntimeError(f"Webpage audit failed: {str(exc)}")
    finally:
        try:
            page.unroute("**/*")
        except Exception:
            pass
        try:
            page.close()
        except Exception:
            pass
        try:
            context.close()
        except Exception:
            pass

    _emit("processing_violations", "Structuring accessibility violations and calculating compliance score...")
    raw_violations = axe_results.get("violations", [])
    raw_passes = axe_results.get("passes", [])

    critical_count = 0
    serious_count = 0
    moderate_count = 0
    minor_count = 0
    processed_violations: List[Dict[str, Any]] = []

    for item in raw_violations:
        rule_id = item.get("id", "unknown")
        impact = (item.get("impact") or "minor").lower()
        title = item.get("help", rule_id)
        description = item.get("description", "")
        help_url = item.get("helpUrl", "")

        wcag_tags = [t for t in item.get("tags", []) if t.startswith("wcag")]
        wcag_criteria = ", ".join(wcag_tags).upper() if wcag_tags else "WCAG 2.2"

        if impact == "critical":
            critical_count += 1
        elif impact == "serious":
            serious_count += 1
        elif impact == "moderate":
            moderate_count += 1
        else:
            minor_count += 1

        nodes = item.get("nodes", [])
        if nodes:
            for node in nodes[:3]:
                target = " ".join(node.get("target", []))
                html = node.get("html", "")
                processed_violations.append({
                    "rule_id": rule_id,
                    "title": title,
                    "description": description,
                    "impact": impact,
                    "wcag_criteria": wcag_criteria,
                    "affected_element": target,
                    "html_snippet": html[:600],
                    "help_url": help_url,
                    "severity": impact,
                })
        else:
            processed_violations.append({
                "rule_id": rule_id,
                "title": title,
                "description": description,
                "impact": impact,
                "wcag_criteria": wcag_criteria,
                "affected_element": "Document DOM",
                "html_snippet": "",
                "help_url": help_url,
                "severity": impact,
            })

    passed_count = len(raw_passes)
    total_violations = len(processed_violations)
    score = calculate_score(critical_count, serious_count, moderate_count, minor_count, passed_count)
    domain = urlparse(url).netloc
    t_scanner_total = time.perf_counter() - t_total_start

    timings = {
        "browser_init_s": round(t_browser_init, 3),
        "navigation_s": round(t_nav, 3),
        "readiness_s": round(t_ready, 3),
        "axe_s": round(t_axe, 3),
        "scanner_total_s": round(t_scanner_total, 3),
    }

    logger.info(
        f"Audit completed for {url} in {timings['scanner_total_s']}s "
        f"(browser={timings['browser_init_s']}s, nav={timings['navigation_s']}s, "
        f"ready={timings['readiness_s']}s, axe={timings['axe_s']}s): "
        f"score={score}, total_violations={total_violations}, "
        f"critical={critical_count}, serious={serious_count}, moderate={moderate_count}, minor={minor_count}"
    )

    return {
        "url": url,
        "domain": domain,
        "accessibility_score": score,
        "total_violations": total_violations,
        "critical_count": critical_count,
        "serious_count": serious_count,
        "moderate_count": moderate_count,
        "minor_count": minor_count,
        "passed_count": passed_count,
        "scan_status": "completed",
        "violations": processed_violations,
        "timings": timings,
    }


async def run_accessibility_scan(
    url: str,
    wcag_level: str = "AA",
    progress_cb: Optional[Callable[[str, str], None]] = None,
    request_origin: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Executes a real automated accessibility audit on a public website.
    - Locally: runs Python Playwright + Chromium on a dedicated reusable worker thread.
    - On Vercel (or when SCAN_RUNNER_URL is set): delegates browser execution to
      the Vercel Node.js runner (`api/scan-runner.mjs`) powered by @sparticuz/chromium.
    """
    # 1. SSRF & Security Validation (always enforced before any browser launch)
    is_safe, error_msg = is_safe_public_url(url, block_private_ips=settings.BLOCK_PRIVATE_IPS)
    if not is_safe:
        raise ValueError(f"URL Security Error: {error_msg}")

    # 2. Serverless Node.js runner on Vercel; local Playwright worker otherwise
    runner_url = _resolve_node_runner_url(request_origin=request_origin)
    if runner_url:
        return await _run_remote_node_scan(url, wcag_level, runner_url, progress_cb=progress_cb)

    loop = asyncio.get_running_loop()
    future = _browser_manager.submit(_execute_sync_scan, url, wcag_level, progress_cb)
    return await asyncio.wrap_future(future, loop=loop)
