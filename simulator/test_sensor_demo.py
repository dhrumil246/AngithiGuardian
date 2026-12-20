"""Armed real-sensor demo: stages from a rise above the armed baseline, chain start, I'm awake, expiry."""
import json
import time
from datetime import datetime, timezone

import boto3
import pytest
from moto import mock_aws

from backend.raw import demo
from backend.raw.handler import acknowledge, history, ingest
from simulator.local import envelope, setup


@pytest.fixture
def sensor(monkeypatch):
    monkeypatch.setenv("TABLE", "demo")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "ap-south-1")
    monkeypatch.setenv("CALLS", "fake")
    with mock_aws():
        setup()
        table = boto3.resource("dynamodb").Table("demo")
        clock = {"t": int(time.time()) - 60}

        def send(raw, count=1):
            for _ in range(count):
                stamp = datetime.fromtimestamp(clock["t"], timezone.utc).strftime(demo.FORMAT)
                msg = dict(deviceId="device-001", timestamp=stamp, sensor="mq2", rawAdc=raw, adcResolution=12,
                           analogPin=34, readingType="raw_adc", mode="hardware")
                assert ingest(envelope(msg), None) == "stored"
                clock["t"] += 1
            return json.loads(history({}, None)["body"])[-1]
        yield send, table, clock


def statuses(rows):
    return [r["status"] for i, r in enumerate(rows) if i == 0 or r["status"] != rows[i - 1]["status"]]


def test_unarmed_sensor_only_monitors(sensor):
    send, _, _ = sensor
    assert send(130, 5)["status"] == "Monitoring"
    assert send(900, 15)["status"] == "Monitoring"   # a big rise does nothing until armed


def test_arming_needs_live_readings_and_sets_median_baseline(sensor):
    send, table, _ = sensor
    assert demo.arm({})["statusCode"] == 409
    for raw in (120, 140, 130, 500, 125, 135):
        send(raw)
    reply = demo.arm({})
    assert reply["statusCode"] == 200 and json.loads(reply["body"])["baseline"] == 135
    assert send(140)["status"] == "Armed"
    assert demo.arm({"body": "off"})["statusCode"] == 200
    assert send(140)["status"] == "Monitoring"


def test_swab_rise_runs_watch_act_call_and_recovery(sensor):
    send, table, _ = sensor
    send(130, 6)
    demo.arm({})
    assert send(150)["status"] == "Armed"
    assert send(130 + demo.WATCH_RISE)["status"] == "Watch"
    act = send(130 + demo.ACT_RISE)
    assert act["status"] == "Act"
    send(130 + demo.ACT_RISE, demo.ACT_HOLD - 1)
    call = send(130 + demo.ACT_RISE)
    assert call["status"] == "Call" and call["callState"] == "calling" and call["calls"][0]["status"] == "ringing"
    assert send(130 + demo.WATCH_RISE)["status"] == "Call"
    assert send(130)["status"] == "Call"            # the chain is still ringing, so Call holds
    assert demo.answer({"body": call["timestamp"]})["statusCode"] == 200
    assert send(130)["status"] == "Recovery"
    assert send(130, demo.CLEAR_HOLD)["status"] == "Armed"
    rows = json.loads(history({}, None)["body"])
    assert statuses(rows) == ["Monitoring", "Armed", "Watch", "Act", "Call", "Recovery", "Armed"]
    incident = next(r for r in rows if r["timestamp"] == call["timestamp"])
    assert incident["callState"] == "acknowledged" and incident["ackBy"] == "Rahul"


def test_fake_ring_timeouts_follow_device_samples(sensor, monkeypatch):
    send, _, _ = sensor
    monkeypatch.setattr(demo, "RING", 0)  # every sample ends the current ring
    send(130, 6)
    demo.arm({})
    send(130 + demo.ACT_RISE, demo.ACT_HOLD + 3)
    call = send(130 + demo.ACT_RISE, 4)
    incident = demo.row(boto3.resource("dynamodb").Table("demo"), call["stageSince"])
    assert incident["callState"] == "exhausted" and len(incident["calls"]) == 3


def test_im_awake_in_act_prevents_the_call(sensor):
    send, _, clock = sensor
    clock["t"] = int(time.time()) - 14   # acknowledge only accepts a run with a sample in the last 15 s
    send(130, 5)
    demo.arm({})
    send(130 + demo.WATCH_RISE)
    act = send(130 + demo.ACT_RISE)
    send(130 + demo.ACT_RISE, 2)
    assert acknowledge({"body": "awake:" + act["stageSince"]}, None)["statusCode"] == 200
    later = send(130 + demo.ACT_RISE, demo.ACT_HOLD + 2)
    assert later["status"] == "Act" and later["awakeAt"]
    assert send(130)["status"] == "Recovery"


def test_expired_arm_is_ignored(sensor):
    send, table, _ = sensor
    send(130, 6)
    table.put_item(Item={**demo.ARM, "baseline": 130, "expires": int(time.time()) - 1})
    assert send(900)["status"] == "Monitoring"


def test_cannot_rearm_during_an_incident(sensor):
    send, _, _ = sensor
    send(130, 6)
    demo.arm({})
    send(130 + demo.WATCH_RISE)
    assert demo.arm({})["statusCode"] == 409


def test_loose_wire_spike_never_escalates(sensor):
    send, _, _ = sensor
    send(145, 6)
    demo.arm({})
    send(145 + demo.WATCH_RISE)                       # Watch
    assert send(2832)["status"] == "Armed"            # the recorded loose-ground spike drops the incident
    send(2830, 10)
    assert send(87)["faultAt"]                        # the fall back is a jump too
    for raw in (145, 229, 304, 352, 371, 384, 390):   # the recorded ramp after the wire was re-seated
        assert send(raw)["status"] == "Armed"
    send(400, demo.SETTLE)
    assert send(400)["status"] in ("Watch", "Act")    # escalation resumes once settled


def test_recorded_swab_reaches_call(sensor):
    send, _, _ = sensor
    send(145, 6)
    demo.arm({})
    swab = [202, 352, 322, 391, 448, 361, 306, 358, 343, 332, 419, 534, 545, 542, 530, 535, 592, 576, 530]
    stages = [send(raw)["status"] for raw in swab]
    assert stages[0] == "Armed" and "Watch" in stages and stages[-1] == "Call"


def test_oled_hears_each_step(sensor, monkeypatch):
    send, _, _ = sensor
    shown = []
    monkeypatch.setattr(demo, "notify", lambda title, detail="", blink=False: shown.append(title))
    send(145, 6)
    demo.arm({})
    send(145)
    send(145 + demo.WATCH_RISE)
    send(145 + demo.ACT_RISE, demo.ACT_HOLD + 1)
    call = send(145 + demo.ACT_RISE)
    demo.answer({"body": call["stageSince"]})
    send(2900)
    demo.arm({"body": "off"})
    assert shown == ["ARMED", "WATCH", "WAKE UP!", "CALLING", "RAHUL", "CHECK WIRE", ""]


def test_notify_payload_matches_firmware_parser(monkeypatch):
    sent = []

    class Client:
        def publish(self, **kwargs):
            sent.append(kwargs)
    monkeypatch.setattr(demo.boto3, "client", lambda name: Client())
    demo.notify("CALLING", "Heet (1 of 3)", True)
    payload = sent[0]["payload"].decode()
    assert sent[0]["topic"] == demo.ALERT_TOPIC
    assert '"title":"CALLING"' in payload and '"detail":"Heet (1 of 3)"' in payload and '"blink":true' in payload
