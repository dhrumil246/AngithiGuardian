"""Compare one certificate-authenticated MQTT event with both AWS storage and the UI."""
import json
import os
from pathlib import Path
from datetime import datetime, timezone
from urllib.request import urlopen
from urllib.error import HTTPError

import boto3
from playwright.sync_api import sync_playwright

from simulator.publish_simulated_readings import reading, connect, publish

stack = json.loads(Path(".local/stack.json").read_text())
url = os.environ.get("DEMO_URL", "http://localhost:5173")
try:
    urlopen(stack["ApiUrl"]+"/readings",timeout=10)
except HTTPError as exc:
    assert exc.code == 401
    print("Anonymous GET rejected")
else:
    raise AssertionError("Authentication required")

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page()
    page.goto(url, wait_until="domcontentloaded")
    page.locator('[name=email]').fill("demo@example.invalid",timeout=10000)
    page.locator('[name=password]').fill(Path(".local/demo-password").read_text().strip())
    page.locator('form button').click()
    page.get_by_text("Sign out",exact=True).wait_for(timeout=12000)
    client = connect()
    try:
        msg = reading(1842, "Baseline", datetime.now(timezone.utc))
        publish(client, msg)
        page.get_by_text(msg["timestamp"].replace("T"," ").replace("Z"," UTC"),exact=False).wait_for(timeout=20000)
        assert page.locator(".raw-value b").inner_text()=="1842"
        print("Authenticated dashboard matched MQTT timestamp and raw value")
        table = boto3.Session(profile_name="angithi",region_name="ap-south-1").resource("dynamodb").Table(stack["TableName"])
        row = table.get_item(Key={"deviceId":"device-001","timestamp":msg["timestamp"]},ConsistentRead=True)["Item"]
        assert all(row[k]==v for k,v in msg.items())
        print("DynamoDB field match",row["timestamp"],row["receivedAt"])
        page.screenshot(path="build/verified.png",full_page=True)
    finally:
        client.disconnect()
        client.loop_stop()
        browser.close()
