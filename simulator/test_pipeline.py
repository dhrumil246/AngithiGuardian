import json
from datetime import datetime, timezone, timedelta

import pytest
from moto import mock_aws

from backend.raw.handler import history, ingest
from simulator.local import setup, envelope
from simulator.publish_simulated_readings import SCENARIOS, reading


@pytest.fixture
def sample(monkeypatch):
    monkeypatch.setenv("TABLE", "demo")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "ap-south-1")
    with mock_aws():
        setup()
        yield reading(1834, "Baseline", datetime.now(timezone.utc))


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_roundtrip(sample, scenario):
    sequence = SCENARIOS[scenario]
    for i, (raw, stage) in enumerate(sequence):
        msg = reading(raw, stage, datetime.now(timezone.utc) - timedelta(seconds=len(sequence)-i))
        assert ingest(envelope(msg), None) == "stored"
        assert ingest(envelope(dict(msg, rawAdc=0)), None) == "duplicate"
    rows = json.loads(history({}, None)["body"])
    assert [(r["rawAdc"], r["status"]) for r in rows] == sequence
    assert all(r["mode"] == "simulated" for r in rows)
    if scenario in ("critical", "rising"):
        assert rows[-1]["trend"] == "Rising"


@pytest.mark.parametrize("patch", [dict(rawAdc=x) for x in (-1, 4096, True, 2.5, "24")] + [
    dict(deviceId="other"), dict(timestamp="bad"), dict(sensor="other"), dict(mode="hardware"),
    dict(coPpm=1), dict(demoStage="other"), dict(analogPin=35), dict(adcResolution=10)])
def test_invalid(sample, patch):
    assert ingest(envelope(dict(sample, **patch)), None) == "invalid"
    assert ingest({"data":"!!!"}, None) == "invalid"
    assert history({}, None)["body"] == "[]"


def test_hardware_never_escalates(sample):
    del sample["demoStage"]
    sample.update(mode="hardware", rawAdc=4095)
    assert ingest(envelope(sample), None) == "stored"
    assert json.loads(history({}, None)["body"])[0]["status"] == "Monitoring"


def test_occupant_response_suppresses_only_current_simulation(sample):
    from backend.raw.handler import acknowledge
    now = datetime.now(timezone.utc)
    def send(stage, offset):
        msg = reading(2000, stage, now - timedelta(seconds=offset))
        assert ingest(envelope(msg), None) == "stored"
        return msg["timestamp"]
    first = send("Act", 6)
    assert acknowledge({"body":first}, None)["statusCode"] == 409
    assert acknowledge({"body":"awake:"+first}, None)["statusCode"] == 200
    call = send("Call", 5)
    row = json.loads(history({}, None)["body"])[-1]
    assert row["status"] == "Act" and row["demoStage"] == "Call" and row["awakeAt"]
    assert acknowledge({"body":call}, None)["statusCode"] == 409
    send("Recovery", 4)
    send("Baseline", 3)
    send("Act", 2)
    next_call = send("Call", 1)
    assert acknowledge({"body":next_call}, None)["statusCode"] == 200


def test_response(sample):
    from backend.raw.handler import acknowledge
    stamp = sample["timestamp"]
    assert acknowledge({"body":stamp}, None)["statusCode"] == 409
    ingest(envelope(dict(sample, demoStage="Call")), None)
    assert acknowledge({"body":"wrong"}, None)["statusCode"] == 409
    assert acknowledge({"body":stamp}, None)["statusCode"] == 200
    original = history({}, None)["body"]
    assert "acknowledgedAt" in original
    assert acknowledge({"body":stamp}, None)["statusCode"] == 200
    assert original == history({}, None)["body"]


def test_hardware_blocks_replay(sample):
    from backend.raw.demo import start
    del sample["demoStage"]
    sample.update(mode="hardware")
    ingest(envelope(sample), None)
    assert start({}, None)["statusCode"] == 409


def test_replay_lock(sample, monkeypatch):
    from backend.raw.demo import start
    from unittest.mock import patch
    monkeypatch.setenv("WORKER","simulator")
    with patch("backend.raw.demo.boto3.client") as client:
        assert start({}, None)["statusCode"] == 202
        assert start({}, None)["statusCode"] == 409
        client.return_value.invoke.assert_called_once()
