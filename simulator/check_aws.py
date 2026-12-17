"""Run against the local MQ-7 Vite server configured for the deployed stack."""
from datetime import datetime, timezone
from time import monotonic

from playwright.sync_api import sync_playwright
from simulator.publish_simulated_readings import connect, publish, reading


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=False)
        page = browser.new_page()
        page.goto("http://localhost:5173", wait_until="domcontentloaded")
        print("Sign in to the MQ-7 dashboard in the opened browser within two minutes.")
        with page.expect_response(lambda r: r.url.startswith("https://") and
                                  r.url.endswith("/readings") and r.status == 200,
                                  timeout=120000):
            page.wait_for_selector("button:has-text('Sign out')", timeout=120000)
        client = connect()
        try:
            msg = reading(1834, "Baseline", datetime.now(timezone.utc))
            publish(client, msg)
            deadline = monotonic() + 45
            while monotonic() < deadline:
                with page.expect_response(lambda r: r.url.startswith("https://") and
                                          r.url.endswith("/readings") and r.status == 200,
                                          timeout=10000) as incoming:
                    page.wait_for_timeout(100)
                if any(all(row.get(k) == v for k, v in msg.items()) for row in incoming.value.json()):
                    page.locator(".raw-value b", has_text="1834").wait_for(timeout=5000)
                    print("Simulated MQTT reading matched authenticated API and dashboard", msg["timestamp"])
                    return
            raise TimeoutError("Published reading missing from authenticated history")
        finally:
            client.disconnect()
            client.loop_stop()
            browser.close()


if __name__ == "__main__":
    main()
