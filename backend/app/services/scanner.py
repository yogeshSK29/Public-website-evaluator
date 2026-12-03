import os
import atexit
import time
import asyncio
import logging
import traceback
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse
from typing import Dict, Any, List, Optional, Callable
from playwright.sync_api import sync_playwright, Browser, Playwright
from app.core.security import is_safe_public_url
from app.core.config import settings

logger = logging.getLogger("accessibility_evaluator.scanner")

# Path to axe.min.js script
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
    worker thread. Eliminates repeated cold Chromium launches (~2s/scan) while
    isolating every scan in its own fresh BrowserContext that is always closed.
    """

    def __init__(self) -> None:
        self._executor: Optional[ThreadPoolExecutor] = None
        self._playwright: Optional[Playwright] = None
        self._browser: Optional[Browser] = None

    def _get_executor(self) -> ThreadPoolExecutor:
        if self._executor is None:
            self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="playwright-browser")
        return self._executor

    def ensure_browser(self) -> Browser:
        """Must ONLY be called on the dedicated Playwright worker thread."""
        if self._browser is not None:
            try:
                if self._browser.is_connected():
                    return self._browser
            except Exception:
                pass
            self._close_on_worker()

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


def _execute_sync_scan(
    url: str,
    wcag_level: str = "AA",
    progress_cb: Optional[Callable[[str, str], None]] = None,
) -> Dict[str, Any]:
    """
    Synchronous worker executed on the dedicated Playwright browser thread.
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

    # Determine WCAG tags based on standard (preserve full WCAG 2.2 rule scope)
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

    # Route filter: abort heavy media streams and third-party ad/tracker scripts
    # without blocking target site HTML, stylesheets, fonts, images, or first-party scripts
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

            # If DOM loaded partially despite timeout, proceed with accessibility evaluation
            if "timeout" in err_str and body_len > 150:
                logger.warning(
                    f"Navigation timed out for {url}, but DOM contains {body_len} bytes. "
                    "Proceeding with accessibility audit."
                )
            else:
                raise nav_err
        t_nav = time.perf_counter() - t_nav_start

        # Smart page-readiness wait: wait briefly for load/hydration rather than a blind 2s sleep
        _emit("preparing_analysis", "Waiting for page layout readiness and injecting axe-core...")
        t_ready_start = time.perf_counter()
        settle_ms = max(150, min(settings.HYDRATION_WAIT_MS, 1000))
        try:
            page.wait_for_load_state("load", timeout=settle_ms)
        except Exception:
            # Do not fail or hang if slow third-party resources haven't triggered window.onload
            pass

        # If page appears to be an unhydrated SPA shell (very little visible text), wait briefly for content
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

        # Inject cached axe-core library
        page.evaluate(axe_script)
        t_ready = time.perf_counter() - t_ready_start

        # Execute full WCAG axe-core evaluation (preserving all rules; only collecting violations & passes)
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
        # Always clean up page and isolated context (shared browser remains clean and ready)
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

    # Process and structure raw axe findings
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

        # Extract WCAG success criteria tags
        wcag_tags = [t for t in item.get("tags", []) if t.startswith("wcag")]
        wcag_criteria = ", ".join(wcag_tags).upper() if wcag_tags else "WCAG 2.2"

        # Count severity
        if impact == "critical":
            critical_count += 1
        elif impact == "serious":
            serious_count += 1
        elif impact == "moderate":
            moderate_count += 1
        else:
            minor_count += 1

        # Extract affected elements from nodes
        nodes = item.get("nodes", [])
        if nodes:
            for node in nodes[:3]:  # Top 3 element instances per rule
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
) -> Dict[str, Any]:
    """
    Executes a real automated accessibility audit on a public website.
    Dispatches to the dedicated single-thread Playwright browser worker so
    Chromium is safely reused without cross-thread greenlet errors.
    """
    # 1. SSRF & Security Validation
    is_safe, error_msg = is_safe_public_url(url, block_private_ips=settings.BLOCK_PRIVATE_IPS)
    if not is_safe:
        raise ValueError(f"URL Security Error: {error_msg}")

    # 2. Execute scan on dedicated Playwright worker thread
    loop = asyncio.get_running_loop()
    future = _browser_manager.submit(_execute_sync_scan, url, wcag_level, progress_cb)
    return await asyncio.wrap_future(future, loop=loop)
