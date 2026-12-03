import asyncio
import os
from playwright.async_api import async_playwright

SCREENSHOT_PATH = r"C:\Users\Yogesh SK\.gemini\antigravity\brain\bdbe3437-6975-4bd6-8410-8dffd0a6f0d5\dashboard_preview.png"

async def test_live_dashboard():
    console_errors = []
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(viewport={'width': 1440, 'height': 900})
        page = await context.new_page()

        # Listen to console errors
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda exc: console_errors.append(str(exc)))

        print("Navigating to http://127.0.0.1:5173...")
        await page.goto("http://127.0.0.1:5173", wait_until="networkidle")
        await page.wait_for_timeout(2000)

        title = await page.title()
        print(f"Page Title: {title}")
        assert "Digital Accessibility Evaluator" in title, f"Unexpected title: {title}"

        # 1. Verify Header & Health
        header_text = await page.locator("header").inner_text()
        print("Header content verified.")
        assert "Online" in header_text or "API:" in header_text, "API status badge missing from header"

        # 2. Verify Stats Cards
        stats_cards = page.locator("text=Websites Scanned")
        assert await stats_cards.count() > 0, "Stats card not found"
        print("Metric overview cards verified.")

        # 3. Take High-Res Screenshot of Dashboard
        os.makedirs(os.path.dirname(SCREENSHOT_PATH), exist_ok=True)
        await page.screenshot(path=SCREENSHOT_PATH, full_page=True)
        print(f"Dashboard screenshot captured at: {SCREENSHOT_PATH}")

        # 4. Test Navigation: Scanner Page
        print("Testing Navigation -> 'New Website Scan'...")
        await page.click("text=New Website Scan")
        await page.wait_for_timeout(500)
        assert await page.locator("text=Website Accessibility Scanner").count() > 0, "Scanner page heading not found"
        assert await page.locator("text=Target Compliance Standard").count() > 0, "Evaluation parameters not found"

        # 5. Test URL validation in Scanner
        print("Testing URL Validation on Scanner page...")
        # A: Empty submit
        scan_btn = page.locator("button:has-text('Scan Website')").first
        url_input = page.locator("#website-url-input")
        
        # B: Invalid localhost submission
        await url_input.fill("http://localhost:3000")
        await scan_btn.click()
        await page.wait_for_timeout(500)
        err_msg = await page.locator("#url-error-msg").inner_text()
        print(f"Security validation trigger output: {err_msg}")
        assert "localhost" in err_msg.lower() or "prohibited" in err_msg.lower(), "Localhost block message not displayed"

        # C: Valid public URL preset
        await page.click("text=W3C WAI")
        await page.wait_for_timeout(300)
        val = await url_input.input_value()
        print(f"Preset URL filled: {val}")
        assert "w3.org" in val, "Preset URL not filled correctly"

        # 6. Test Navigation: History Page
        print("Testing Navigation -> 'Scan History'...")
        await page.click("text=Scan History")
        await page.wait_for_timeout(500)
        assert await page.locator("text=Evaluation Scan History").count() > 0, "History heading not found"
        assert await page.locator("text=Evaluation History is Empty").count() > 0, "Empty state not found in empty history"
        print("Empty state verified cleanly.")

        # 7. Test Navigation: About Page
        print("Testing Navigation -> 'About Project'...")
        await page.click("text=About Project")
        await page.wait_for_timeout(500)
        assert await page.locator("text=Digital Accessibility Evaluation & Improvement").count() > 0, "About title not found"
        assert await page.locator("text=Perceivable").count() > 0, "POUR principles not found"
        print("About page documentation verified.")

        # 8. Return to Dashboard
        await page.click("text=Dashboard")
        await page.wait_for_timeout(500)
        assert await page.locator("text=Recently Scanned Websites").count() > 0, "Dashboard not restored"
        print("Dashboard navigation verified.")

        await browser.close()

    print("\n--- TEST SUMMARY ---")
    print(f"Total Console Errors: {len(console_errors)}")
    if console_errors:
        print("Console errors found:", console_errors)
    else:
        print("Zero console errors! Frontend execution is completely clean.")

if __name__ == "__main__":
    asyncio.run(test_live_dashboard())
