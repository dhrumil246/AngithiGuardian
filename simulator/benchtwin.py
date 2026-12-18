"""Replay one measured sample per BenchTwin stage through the isolated demo stack."""
import argparse
from datetime import datetime, timezone
from itertools import groupby
import json
from pathlib import Path
import re
import time

from simulator.publish_simulated_readings import connect, publish, reading

LINE = re.compile(r"(?:Gas Sensor|SIM) \| RAW: (\d{1,4})(?: \| (BASELINE|WATCH|HIGH|ACT))?")


def stages(text):
    level = 0
    samples = []
    for line in text.splitlines():
        line = line.strip()
        if "Guru Meditation" in line or "panic'ed" in line:
            raise ValueError("Simulator panic in recording")
        if not line.startswith(("Gas Sensor |", "SIM |")):
            continue
        match = LINE.fullmatch(line)
        if not match or not 0 < int(match[1]) < 4095:
            raise ValueError("Invalid or endpoint ADC sample")
        raw = int(match[1])
        if raw >= 1900:
            level = 2
        elif raw < 800:
            level = 0
        elif 950 <= raw < 1750 or (raw >= 1750 and level == 0) or (raw < 950 and level == 2):
            level = 1
        stage = ("Baseline", "Watch", "Act")[level]
        if match[2] and match[2].replace("HIGH", "ACT") != stage.upper():
            raise ValueError("Stage mismatch. Use a complete recording from startup.")
        samples.append((raw, stage))
    if not samples:
        raise ValueError("No BenchTwin readings")
    groups = [list(g) for _, g in groupby(samples, key=lambda item: item[1])]
    return [group[len(group)//2] for group in groups]


def verify_hosted(points):
    from playwright.sync_api import sync_playwright
    from urllib.parse import urlsplit
    origin = json.loads(Path(".local/hosting.json").read_text())["origin"]
    api = json.loads(Path(".local/stack.json").read_text())["ApiUrl"].rstrip("/")
    if not origin.startswith("https://") or not urlsplit(origin).hostname.endswith(".amplifyapp.com"):
        raise ValueError("Expected the configured Amplify deployment")
    if len(points) > 20:
        raise ValueError("Use a shorter recording with at most 20 stage changes")
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width":390,"height":844})
        page.goto(origin, wait_until="domcontentloaded", timeout=20000)
        if urlsplit(page.url).netloc != urlsplit(origin).netloc:
            raise ValueError("Unexpected redirect")
        page.locator('[name=email]').fill("demo@example.invalid", timeout=12000)
        page.locator('[name=password]').fill(Path(".local/demo-password").read_text().strip())

        def history(response):
            return response.url == api + "/readings" and response.request.method == "GET" and response.status == 200

        with page.expect_response(history, timeout=20000) as initial:
            page.locator("form button").click()
        rows = initial.value.json()
        if rows and time.time() - datetime.fromisoformat(rows[-1]["receivedAt"]).timestamp() < 65:
            raise SystemExit("Recent telemetry. Wait until the device and other replays are idle.")
        client = connect()
        try:
            for i, (raw, stage) in enumerate(points):
                msg = reading(raw, stage, datetime.now(timezone.utc))
                publish(client, msg)
                deadline = time.monotonic() + 20
                while time.monotonic() < deadline:
                    rows = page.wait_for_event("response", predicate=history, timeout=10000).json()
                    if rows and all(rows[-1].get(k) == v for k, v in msg.items()):
                        break
                else:
                    raise RuntimeError("Published sample did not reach dashboard API")
                panel = page.locator(f'[data-stage="{stage}"]')
                panel.get_by_text(msg["timestamp"].replace("T"," ").replace("Z"," UTC"), exact=False).wait_for(timeout=5000)
                if panel.locator(".raw-value b").inner_text() != str(raw):
                    raise RuntimeError("Dashboard value mismatch")
                print("Verified simulated MQTT, API and UI", msg["timestamp"], raw, stage, flush=True)
                page.screenshot(path=f"build/core-{i}-{stage}.png", full_page=True)
                if i + 1 < len(points):
                    time.sleep(1.1)
        finally:
            client.disconnect()
            client.loop_stop()
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--aws", action="store_true", help="Publish simulated readings and verify the hosted dashboard")
    args = parser.parse_args()
    points = stages(args.log.read_text(encoding="utf-8-sig"))
    print("BenchTwin simulated replay", points, flush=True)
    if args.aws:
        verify_hosted(points)
