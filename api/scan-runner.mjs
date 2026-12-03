/**
 * Vercel Node.js Serverless Function for headless Chromium + axe-core WCAG 2.2 evaluation.
 * Uses playwright-core + @sparticuz/chromium (which bundles Amazon Linux 2023 shared libs)
 * so Chromium executes reliably on Vercel Hobby without root apt/dnf access.
 */
import chromium from '@sparticuz/chromium';
import { chromium as playwrightChromium } from 'playwright-core';
import axe from 'axe-core';

const BLOCKED_RESOURCE_TYPES = new Set(['media', 'websocket', 'eventsource', 'manifest']);

const BLOCKED_THIRD_PARTY_DOMAINS = [
  'doubleclick.net',
  'googlesyndication.com',
  'google-analytics.com',
  'googletagmanager.com',
  'googleadservices.com',
  'adservice.google.com',
  'connect.facebook.net',
  'facebook.com/tr',
  'hotjar.com',
  'clarity.ms',
  'amazon-adsystem.com',
  'taboola.com',
  'outbrain.com',
  'criteo.com',
  'criteo.net',
  'quantserve.com',
  'scorecardresearch.com',
  'newrelic.com',
  'nr-data.net',
  'segment.io',
  'segment.com',
  'mixpanel.com',
  'intercom.io',
  'cdn.heapanalytics.com',
  'adsrvr.org',
  'rubiconproject.com',
  'pubmatic.com',
  'openx.net',
  'casalemedia.com',
  'chartbeat.com',
  'chartbeat.net',
  'omtrdc.net',
  '2o7.net',
];

function isBlockedThirdParty(reqUrl, targetHost) {
  try {
    const reqHost = (new URL(reqUrl).hostname || '').toLowerCase();
    if (!reqHost || reqHost === targetHost || reqHost.endsWith(`.${targetHost}`)) {
      return false;
    }
    const lowerUrl = reqUrl.toLowerCase();
    for (const blocked of BLOCKED_THIRD_PARTY_DOMAINS) {
      if (blocked.includes('/')) {
        if (lowerUrl.includes(blocked)) return true;
      } else if (reqHost === blocked || reqHost.endsWith(`.${blocked}`)) {
        return true;
      }
    }
  } catch {
    return false;
  }
  return false;
}

function calculateScore(critical, serious, moderate, minor) {
  const penalty = critical * 10.0 + serious * 5.0 + moderate * 2.0 + minor * 1.0;
  const clamped = Math.max(0.0, Math.min(100.0, 100.0 - penalty));
  return Math.round(clamped * 10) / 10;
}

export default async function handler(req, res) {
  if (req.method !== 'POST') {
    return res.status(405).json({ detail: 'Method not allowed. Use POST.' });
  }

  // Optional internal token check when SCAN_RUNNER_SECRET is configured
  const expectedSecret = (process.env.SCAN_RUNNER_SECRET || '').trim();
  if (expectedSecret) {
    const provided = (req.headers['x-accesspulse-runner-token'] || '').toString().trim();
    if (provided !== expectedSecret) {
      return res.status(403).json({ detail: 'Forbidden: invalid runner token.' });
    }
  }

  const body = typeof req.body === 'string' ? JSON.parse(req.body || '{}') : (req.body || {});
  const url = (body.url || '').trim();
  const wcagLevel = (body.wcag_level || 'AA').toUpperCase();
  const navTimeoutMs = Math.max(5000, Math.min(Number(body.nav_timeout_ms) || 20000, 35000));
  const hydrationWaitMs = Math.max(150, Math.min(Number(body.hydration_wait_ms) || 600, 1500));
  const axeTimeoutMs = Math.max(5000, Math.min(Number(body.axe_timeout_ms) || 15000, 25000));

  if (!url) {
    return res.status(400).json({ detail: 'Missing required "url" field.' });
  }

  let parsedUrl;
  try {
    parsedUrl = new URL(url);
    if (parsedUrl.protocol !== 'http:' && parsedUrl.protocol !== 'https:') {
      return res.status(400).json({ detail: 'Only http:// and https:// URLs are supported.' });
    }
  } catch {
    return res.status(400).json({ detail: 'Invalid URL format.' });
  }

  const targetHost = parsedUrl.hostname.toLowerCase();
  const tags = ['wcag2a', 'wcag21a'];
  if (wcagLevel === 'AA') {
    tags.push('wcag2aa', 'wcag21aa', 'wcag22aa');
  }

  const tTotalStart = performance.now();
  let browser = null;
  let context = null;
  let page = null;

  try {
    const tBrowserStart = performance.now();
    const executablePath = await chromium.executablePath();
    browser = await playwrightChromium.launch({
      executablePath,
      headless: true,
      args: [
        ...chromium.args,
        '--no-sandbox',
        '--disable-setuid-sandbox',
        '--disable-dev-shm-usage',
        '--disable-gpu',
        '--mute-audio',
      ],
    });

    context = await browser.newContext({
      viewport: { width: 1366, height: 768 },
      userAgent:
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36 AccessPulse-Auditor/1.0',
      ignoreHTTPSErrors: false,
    });
    page = await context.newPage();
    const tBrowserInit = (performance.now() - tBrowserStart) / 1000;

    await page.route('**/*', (route) => {
      try {
        const request = route.request();
        if (BLOCKED_RESOURCE_TYPES.has(request.resourceType())) {
          return route.abort();
        }
        if (isBlockedThirdParty(request.url(), targetHost)) {
          return route.abort();
        }
        return route.continue();
      } catch {
        return route.continue();
      }
    });

    const tNavStart = performance.now();
    try {
      await page.goto(url, { waitUntil: 'domcontentloaded', timeout: navTimeoutMs });
    } catch (navErr) {
      const errStr = String(navErr || '').toLowerCase();
      let bodyLen = 0;
      try {
        bodyLen = await page.evaluate(() => (document.body ? document.body.innerHTML.length : 0));
      } catch {
        bodyLen = 0;
      }
      if (!(errStr.includes('timeout') && bodyLen > 150)) {
        throw navErr;
      }
    }
    const tNav = (performance.now() - tNavStart) / 1000;

    const tReadyStart = performance.now();
    try {
      await page.waitForLoadState('load', { timeout: hydrationWaitMs });
    } catch {
      // Do not hang on slow third-party resources
    }

    try {
      let textLen = await page.evaluate(() =>
        document.body && document.body.innerText ? document.body.innerText.trim().length : 0
      );
      if (textLen < 50) {
        const deadline = performance.now() + 1000;
        while (performance.now() < deadline) {
          await page.waitForTimeout(150);
          textLen = await page.evaluate(() =>
            document.body && document.body.innerText ? document.body.innerText.trim().length : 0
          );
          if (textLen >= 50) break;
        }
      }
    } catch {
      // Proceed even if innerText check fails
    }

    // Inject axe-core source bundled via npm dependency
    await page.evaluate(axe.source);
    const tReady = (performance.now() - tReadyStart) / 1000;

    const tAxeStart = performance.now();
    const axeResults = await page.evaluate(
      ([runTags, timeoutMs]) => {
        return new Promise((resolve, reject) => {
          const timer = setTimeout(() => {
            reject(new Error(`axe-core evaluation timed out after ${timeoutMs / 1000}s`));
          }, timeoutMs);
          window.axe.run(
            {
              runOnly: { type: 'tag', values: runTags },
              resultTypes: ['violations', 'passes'],
            },
            (err, results) => {
              clearTimeout(timer);
              if (err) reject(err.message || String(err));
              else resolve(results);
            }
          );
        });
      },
      [tags, axeTimeoutMs]
    );
    const tAxe = (performance.now() - tAxeStart) / 1000;

    const rawViolations = axeResults?.violations || [];
    const rawPasses = axeResults?.passes || [];

    let criticalCount = 0;
    let seriousCount = 0;
    let moderateCount = 0;
    let minorCount = 0;
    const processedViolations = [];

    for (const item of rawViolations) {
      const ruleId = item.id || 'unknown';
      const impact = (item.impact || 'minor').toLowerCase();
      const title = item.help || ruleId;
      const description = item.description || '';
      const helpUrl = item.helpUrl || '';
      const wcagTags = (item.tags || []).filter((t) => t.startsWith('wcag'));
      const wcagCriteria = wcagTags.length > 0 ? wcagTags.join(', ').toUpperCase() : 'WCAG 2.2';

      if (impact === 'critical') criticalCount += 1;
      else if (impact === 'serious') seriousCount += 1;
      else if (impact === 'moderate') moderateCount += 1;
      else minorCount += 1;

      const nodes = item.nodes || [];
      if (nodes.length > 0) {
        for (const node of nodes.slice(0, 3)) {
          const target = Array.isArray(node.target) ? node.target.join(' ') : String(node.target || '');
          const html = (node.html || '').slice(0, 600);
          processedViolations.push({
            rule_id: ruleId,
            title,
            description,
            impact,
            wcag_criteria: wcagCriteria,
            affected_element: target,
            html_snippet: html,
            help_url: helpUrl,
            severity: impact,
          });
        }
      } else {
        processedViolations.push({
          rule_id: ruleId,
          title,
          description,
          impact,
          wcag_criteria: wcagCriteria,
          affected_element: 'Document DOM',
          html_snippet: '',
          help_url: helpUrl,
          severity: impact,
        });
      }
    }

    const passedCount = rawPasses.length;
    const totalViolations = processedViolations.length;
    const score = calculateScore(criticalCount, seriousCount, moderateCount, minorCount);
    const tScannerTotal = (performance.now() - tTotalStart) / 1000;

    return res.status(200).json({
      url,
      domain: parsedUrl.host,
      accessibility_score: score,
      total_violations: totalViolations,
      critical_count: criticalCount,
      serious_count: seriousCount,
      moderate_count: moderateCount,
      minor_count: minorCount,
      passed_count: passedCount,
      scan_status: 'completed',
      violations: processedViolations,
      timings: {
        browser_init_s: Number(tBrowserInit.toFixed(3)),
        navigation_s: Number(tNav.toFixed(3)),
        readiness_s: Number(tReady.toFixed(3)),
        axe_s: Number(tAxe.toFixed(3)),
        scanner_total_s: Number(tScannerTotal.toFixed(3)),
      },
    });
  } catch (err) {
    return res.status(500).json({
      detail: `Webpage audit failed: ${err?.message || String(err)}`,
    });
  } finally {
    if (page) {
      try { await page.unroute('**/*'); } catch {}
      try { await page.close(); } catch {}
    }
    if (context) {
      try { await context.close(); } catch {}
    }
    if (browser) {
      try { await browser.close(); } catch {}
    }
  }
}
