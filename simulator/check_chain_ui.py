"""Run the local night twice in Chromium with fake calls: Meera answers in the app, then nobody answers.
No AWS and no phone calls. Screenshots go to build/chain-*.png. Run from the repository root."""
import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

ORIGIN = "http://localhost:5173"  # simulator.local only accepts POSTs from this origin


def wait(url, process):
    for _ in range(100):
        if process.poll() is not None:
            raise RuntimeError(f"{url} server exited during startup")
        try:
            with urlopen(url, timeout=1):
                return
        except OSError as exc:
            if getattr(exc, "code", None):  # an HTTP error still means the server is up
                return
            time.sleep(.2)
    raise RuntimeError(f"{url} did not start")


def run_night(page):
    page.get_by_role("button", name="Run the night").click()
    page.get_by_text("Calling Rahul", exact=True).wait_for(timeout=45000)
    assert "Simulated calls · no phone dialled" in page.locator(".chain").inner_text()


def main():
    Path("build").mkdir(exist_ok=True)
    env = dict(os.environ, CALLS="fake", VITE_API_URL="", VITE_USER_POOL_ID="", VITE_USER_POOL_CLIENT_ID="")
    api = subprocess.Popen([sys.executable, "-m", "simulator.local"], env=env, stderr=subprocess.DEVNULL)
    web = subprocess.Popen(["node", "node_modules/vite/bin/vite.js", "--mode", "mq7", "--host", "localhost",
                            "--port", "5173", "--strictPort"], cwd="web", env=env, stdout=subprocess.DEVNULL)
    try:
        wait("http://127.0.0.1:8787/readings", api)
        wait(ORIGIN, web)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.goto(ORIGIN)
            run_night(page)
            page.get_by_text("Calling Meera", exact=True).wait_for(timeout=20000)
            assert "No answer" in page.locator(".chain li").first.inner_text()
            page.screenshot(path="build/chain-ringing.png")
            page.get_by_text("Press 1 to answer", exact=True).click()
            page.get_by_text("Family acknowledged", exact=True).wait_for(timeout=8000)
            assert "Meera answered in the app" in page.locator(".chain").inner_text()
            page.screenshot(path="build/chain-answered.png")
            print("Night 1 passed: Rahul missed, Meera answered in the app")
            page.locator('[data-stage="Recovery"]').wait_for(timeout=15000)
            page.locator('[data-stage="Baseline"]').wait_for(timeout=30000)
            time.sleep(6)  # the local worker releases its lock after the last Baseline sample

            page.set_viewport_size({"width": 390, "height": 844})
            run_night(page)
            page.get_by_text("Nobody answered", exact=True).wait_for(timeout=60000)
            text = page.locator(".chain").inner_text()
            assert text.count("No answer") == 3 and "Next step · not dialled in this demo" in text
            assert page.locator(".raw-view").evaluate("el => el.scrollWidth <= el.clientWidth")
            page.locator(".chain").screenshot(path="build/chain-nobody.png")
            print("Night 2 passed: all three missed, 112 shown as not dialled, no horizontal overflow at 390 px")
            browser.close()
    finally:
        for process in (web, api):
            process.terminate()
            process.wait()


if __name__ == "__main__":
    main()
