"""Verify call opt-in and cancellation against a local stub. Deny all external requests."""
from datetime import datetime, timezone
import os
import subprocess
import time
from urllib.request import urlopen

from playwright.sync_api import sync_playwright


def main():
    origin = "http://127.0.0.1:5192"
    env = dict(os.environ, VITE_API_URL=origin+"/mock", VITE_USER_POOL_ID="test", VITE_USER_POOL_CLIENT_ID="test")
    server = subprocess.Popen(
        ["node", "node_modules/vite/bin/vite.js", "--mode", "mq7", "--host", "127.0.0.1",
         "--port", "5192", "--strictPort"], cwd="web", env=env, stdout=subprocess.DEVNULL)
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

            for hardware in (True, False):
                page = browser.new_page(viewport={"width":360,"height":840})
                page.set_default_timeout(7000)
                requests = []
                ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                rows = [dict(timestamp=ts, receivedAt=ts, mode="hardware", sensor="mq2", rawAdc=142,
                             status="Monitoring", trend="Steady")] if hardware else []
                control = {"configured":"twilio"}

                def intercept(route):
                    req = route.request
                    if not req.url.startswith(origin + "/"):
                        return route.abort()
                    if "/src/auth.ts" in req.url:
                        return route.fulfill(content_type="application/javascript", body=(
                            "export const idToken=async()=> 'local', signIn=()=>{}, signOut=()=>{};"))
                    if "/mock/readings?" in req.url:
                        return route.fulfill(json={"rows":rows,"control":control})
                    if "/mock/" in req.url:
                        requests.append((req.url.split("/")[-1],req.post_data))
                        return route.fulfill(body="OK")
                    route.continue_()

                page.route("**/*",intercept)
                page.goto(origin)
                live = page.locator(".live-call")
                live.wait_for()
                assert "real calls" in live.inner_text().lower()
                page.once("dialog",lambda d:d.dismiss())
                live.click()
                assert requests == []
                endpoint = "arm" if hardware else "replay"
                with page.expect_response(lambda r:r.url.endswith("/"+endpoint)):
                    page.get_by_text("no calls",exact=False).first.click()
                page.once("dialog",lambda d:d.accept())
                with page.expect_response(lambda r:r.url.endswith("/"+endpoint)):
                    live.click()
                assert requests == [(endpoint,"fake"),(endpoint,"confirm-real-calls")]
                control.update(kind="hardware" if hardware else "replay",mode="twilio")
                rows.clear()
                stop = page.get_by_text("cancel calls",exact=False)
                stop.wait_for()
                with page.expect_response(lambda r:r.url.endswith("/arm")):
                    stop.click()
                assert requests[-1] == ("arm","off")
                assert page.locator(".raw-view").evaluate("e=>e.scrollWidth<=e.clientWidth")
                print(endpoint,"opt-in, dismissal, phone-free action and stop without telemetry passed")
                page.close()
            browser.close()
    finally:
        server.terminate()
        server.wait()


if __name__ == "__main__":
    main()
