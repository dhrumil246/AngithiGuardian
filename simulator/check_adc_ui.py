"""Exercise endpoint warnings on a mobile viewport without AWS or a serial device."""
from datetime import datetime, timezone
import os
import subprocess
import time
from urllib.request import urlopen

from playwright.sync_api import sync_playwright


def main():
    origin = "http://127.0.0.1:5186"
    env = dict(os.environ, VITE_API_URL="", VITE_USER_POOL_ID="", VITE_USER_POOL_CLIENT_ID="")
    server = subprocess.Popen(
        ["node", "node_modules/vite/bin/vite.js", "--mode", "mq7", "--host", "127.0.0.1",
         "--port", "5186", "--strictPort"], cwd="web", env=env, stdout=subprocess.DEVNULL)
    try:
        for _ in range(30):
            if server.poll() is not None:
                raise RuntimeError("Vite exited during startup")
            try:
                with urlopen(origin, timeout=1):
                    break
            except OSError:
                time.sleep(.2)
        else:
            raise RuntimeError("Vite did not start")
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for mode, raw, warning in [('hardware', 0, 'lower'), ('hardware', 3, 'lower'),
                                       ('hardware', 4, ''), ('hardware', 4095, 'upper'),
                                       ('hardware', 1300, ''), ('simulated', 0, '')]:
                page = browser.new_page(viewport={"width": 360, "height": 840})
                ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                row = dict(timestamp=ts, receivedAt=ts, mode=mode, rawAdc=raw,
                           status="Monitoring" if mode == "hardware" else "Baseline", trend="Steady")
                page.route("**/readings", lambda route: route.fulfill(
                    json=[row], headers={"Access-Control-Allow-Origin": "*"}))
                page.goto(origin)
                page.locator('.raw-value b').wait_for(timeout=6000)
                notice = page.locator('.raw-warning')
                if warning:
                    assert warning in notice.inner_text(timeout=2000)
                else:
                    assert not notice.count()
                assert page.locator(".raw-view").evaluate("el => el.scrollWidth <= el.clientWidth")
                page.close()
                print(mode, raw, 'passed')
            browser.close()
    finally:
        server.terminate()
        server.wait()


if __name__ == "__main__":
    main()
