import asyncio
from playwright.async_api import async_playwright

async def test_full_scan_flow():
    console_logs = []
    console_errors = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(viewport={'width': 1440, 'height': 900})
        page = await context.new_page()

        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else console_logs.append(msg.text))
        page.on("pageerror", lambda exc: console_errors.append(str(exc)))

        print("1. Opening frontend at http://127.0.0.1:5173...")
        await page.goto("http://127.0.0.1:5173", wait_until="networkidle")
        await page.wait_for_timeout(1000)

        print("2. Clicking 'W3C WAI' preset button...")
        await page.click("text=W3C WAI")
        await page.wait_for_timeout(300)

        url_input = page.locator("#website-url-input")
        val = await url_input.input_value()
        print(f"URL Input value: {val}")
        assert val == "https://www.w3.org/WAI/", f"Unexpected input value: {val}"

        print("3. Clicking 'Scan Website' button...")
        scan_btn = page.locator("button:has-text('Scan Website')").first
        await scan_btn.click()

        print("4. Verifying loading indicator modal appears...")
        loading_dialog = page.locator("text=Evaluating Web Accessibility")
        await loading_dialog.wait_for(state="visible", timeout=5000)
        print("Loading modal is visible and active!")

        print("5. Waiting for scan completion and results view...")
        # Wait up to 35 seconds for real browser audit to complete
        results_header = page.locator("text=Automated WCAG 2.2 Audit Completed")
        await results_header.wait_for(state="visible", timeout=40000)
        print("Results view loaded successfully!")

        score_text = await page.locator("text=/100").inner_text()
        print(f"Verified Score Display: {score_text}")

        violation_card = page.locator("text=meta-refresh")
        assert await violation_card.count() > 0, "Violation 'meta-refresh' not found in results"
        print("Real violation 'meta-refresh' verified in UI!")

        snippet = page.locator("text=<meta http-equiv=\"refresh\" content=\"360\">")
        assert await snippet.count() > 0, "HTML snippet not found in UI"
        print("HTML snippet verified in UI!")

        # Take screenshot of the real results view
        screenshot_path = r"C:\Users\Yogesh SK\.gemini\antigravity\brain\bdbe3437-6975-4bd6-8410-8dffd0a6f0d5\scan_results_w3c.png"
        await page.screenshot(path=screenshot_path, full_page=True)
        print(f"Screenshot of results saved to {screenshot_path}")

        print("\n--- TEST RESULT ---")
        print(f"Console errors: {len(console_errors)}")
        if console_errors:
            print("Errors:", console_errors)
        else:
            print("ZERO console errors during complete live scan flow!")

        await browser.close()

if __name__ == "__main__":
    asyncio.run(test_full_scan_flow())
