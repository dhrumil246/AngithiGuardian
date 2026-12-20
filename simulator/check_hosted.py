"""Hosted simulation test. Exercises the API trigger, subscription-free polling and response."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

origin=json.loads(Path(".local/hosting.json").read_text())["origin"]
with sync_playwright() as pw:
    browser=pw.chromium.launch()
    page=browser.new_page(viewport={"width":390,"height":844})
    page.goto(origin,wait_until="domcontentloaded")
    page.locator('[name=email]').fill("demo@example.invalid")
    page.locator('[name=password]').fill(Path(".local/demo-password").read_text().strip())
    page.locator("form button").click()
    page.get_by_text("Run the night · no calls",exact=True).wait_for(timeout=12000)
    with page.expect_response(lambda r:r.url.endswith("/replay") and r.request.method=="POST") as request:
        page.get_by_text("Run the night · no calls",exact=True).click()
    print("Start",request.value.status,flush=True)
    assert request.value.status==202
    for stage in ("Watch","Act","Call","Recovery","Baseline"):
        page.locator(f'[data-stage="{stage}"]').wait_for(timeout=20000)
        print(stage,flush=True)
        if stage=="Call":
            page.get_by_text("Press 1 to answer",exact=True).click()
            page.get_by_text("Family acknowledged",exact=True).wait_for(timeout=9000)
            page.screenshot(path="build/hosted.png",full_page=True)
    browser.close()
