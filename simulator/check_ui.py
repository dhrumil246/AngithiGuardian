"""Run against the local demo and Vite with Playwright Chromium installed."""
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={"width": 390, "height": 844})
    page.goto("http://localhost:5173", wait_until="domcontentloaded")
    page.get_by_text("Raw MQ-7 ADC").wait_for(timeout=8000)
    page.get_by_role("button", name="critical").click()
    for stage in ("Baseline", "Watch", "Act", "Call"):
        page.locator(f'[data-stage="{stage}"] em').wait_for(timeout=12000)
        page.get_by_text("Connected", exact=True).wait_for(timeout=4000)
        print(stage)
    assert page.locator(".raw-view").evaluate("el => el.scrollWidth <= el.clientWidth")
    page.screenshot(path="build/mobile.png", full_page=True)
    page.set_viewport_size({"width": 1280, "height": 900})
    page.get_by_text("No recent signal").wait_for(timeout=22000)
    page.screenshot(path="build/desktop.png", full_page=True)
    browser.close()
