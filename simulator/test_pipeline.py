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
    if scenario != "baseline":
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
