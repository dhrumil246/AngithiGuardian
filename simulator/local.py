"""Loopback demo. Models the IoT Rule envelope, not MQTT or AWS authentication."""
import base64
import json
import os
import threading
from datetime import datetime, timezone, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer

import boto3
from moto import mock_aws

from backend.raw import demo
from backend.raw.handler import acknowledge, history, ingest
from simulator.publish_simulated_readings import SCENARIOS, reading


def setup():
    os.environ.update(TABLE="demo", AWS_DEFAULT_REGION="ap-south-1")
    boto3.resource("dynamodb").create_table(
        TableName="demo", BillingMode="PAY_PER_REQUEST",
        KeySchema=[dict(AttributeName="deviceId", KeyType="HASH"), dict(AttributeName="timestamp", KeyType="RANGE")],
        AttributeDefinitions=[dict(AttributeName=k, AttributeType="S") for k in ("deviceId", "timestamp")])


def envelope(message):
    return {"data": base64.b64encode(json.dumps(message).encode()).decode()}


def night():
    """Same worker logic as AWS, with ingest in place of IoT Core. CALLS=fake rings nobody."""
    def publish(raw, stage):
        msg = reading(raw, stage, datetime.now(timezone.utc))
        ingest(envelope(msg), None)
        return msg["timestamp"]
    try:
        demo.night(boto3.resource("dynamodb").Table("demo"), publish)
    finally:
        Demo.running.release()


class Demo(BaseHTTPRequestHandler):
    scenario = "baseline"
    start = datetime.now(timezone.utc)
    index = 0
    running = threading.Lock()

    def do_GET(self):
        if self.path != "/readings":
            return self.send_error(404)
        now = datetime.now(timezone.utc)
        while Demo.index < len(SCENARIOS[Demo.scenario]) and Demo.start + timedelta(seconds=Demo.index) <= now:
            sequence = SCENARIOS[Demo.scenario]
            raw, stage = sequence[min(Demo.index, len(sequence) - 1)]
            ingest(envelope(reading(raw, stage, Demo.start + timedelta(seconds=Demo.index))), None)
            Demo.index += 1
        self.reply(history({}, None)["body"])

    def do_POST(self):
        if self.path == "/acknowledge" and self.headers.get("Origin") == "http://localhost:5173":
            body = self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 64)).decode("ascii", "replace")
            result = acknowledge({"body": body}, None)
            return self.reply(result["body"], result["statusCode"])
        if self.path in ("/voice/answer", "/arm") and self.headers.get("Origin") == "http://localhost:5173":
            body = self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 64)).decode("ascii", "replace")
            result = (demo.answer if self.path == "/voice/answer" else demo.arm)({"body": body})
            return self.reply(result["body"], result["statusCode"])
        scenario = self.path.removeprefix("/demo/")
        if self.headers.get("Origin") != "http://localhost:5173" or scenario not in SCENARIOS:
            return self.send_error(403)
        if scenario == "night":
            if not Demo.running.acquire(blocking=False):
                return self.reply("Replay in progress", 409)
            Demo.scenario, Demo.index = scenario, len(SCENARIOS[scenario])  # the worker thread publishes
            threading.Thread(target=night, daemon=True).start()
            return self.reply("{}")
        Demo.scenario = scenario
        Demo.start = datetime.now(timezone.utc).replace(microsecond=0) + timedelta(seconds=1)
        Demo.index = 0
        self.reply("{}")

    def reply(self, body, status=200):
        self.send_response(status)
        self.send_header("Access-Control-Allow-Origin", "http://localhost:5173")
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body.encode())


if __name__ == "__main__":
    os.environ.setdefault("CALLS", "fake")
    with mock_aws():
        setup()
        Demo.start = datetime.now(timezone.utc) - timedelta(seconds=4)
        HTTPServer(("127.0.0.1", 8787), Demo).serve_forever()
