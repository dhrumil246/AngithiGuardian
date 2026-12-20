"""Family call chain on a virtual clock. No network: Twilio is replaced by a recorder."""
import base64
import hashlib
import hmac
import json
import time
from datetime import datetime, timezone
from urllib.parse import urlencode

import boto3
import pytest
from moto import mock_aws

from backend.raw import demo
from backend.raw.handler import acknowledge, history, ingest
from simulator.local import envelope, setup

API = "https://abc.execute-api.ap-south-1.amazonaws.com"
VOICE = {"sid": "AC" + "1" * 32, "token": "secret", "from": "+15550000000",
         "contacts": [{"name": "Rahul", "phone": "+919000000001"}, {"name": "Meera", "phone": "+919000000002"},
                      {"name": "Neighbour", "phone": "+919000000003"}]}


class Night:
    """Runs demo.night on a clock that starts in the past, so ingest accepts every timestamp."""

    def __init__(self):
        self.t = time.time() - 600
        self.hooks, self.stamps, self.dialled = [], {}, []
        self.table = boto3.resource("dynamodb").Table("demo")

    def clock(self):
        return self.t

    def sleep(self, seconds):
        self.t += seconds
        self.hooks = [h for h in self.hooks if not h(self)]

    def publish(self, raw, stage):
        msg = demo.reading(raw, stage, datetime.fromtimestamp(self.t, timezone.utc))
        assert ingest(envelope(msg), None) == "stored"
        self.stamps.setdefault(stage, msg["timestamp"])
        return msg["timestamp"]

    def run(self):
        mode = demo.os.environ.get("CALLS","off")
        control = demo.reserve(self.table, "replay", mode, self.clock())
        demo.night(self.table, self.publish, self.sleep, self.clock, control)
        rows = json.loads(history({}, None)["body"])
        return rows, next(r for r in rows if r["timestamp"] == self.stamps["Call"])


@pytest.fixture
def night(monkeypatch):
    monkeypatch.setenv("TABLE", "demo")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "ap-south-1")
    monkeypatch.setenv("API_URL", API)
    with mock_aws():
        setup()
        n = Night()
        from types import SimpleNamespace
        monkeypatch.setattr(demo, "time", SimpleNamespace(time=n.clock))
        yield n


@pytest.fixture
def phone(night, monkeypatch):
    monkeypatch.setenv("CALLS", "twilio")
    monkeypatch.setattr(demo, "config", lambda: VOICE)
    monkeypatch.setattr(demo, "twilio", lambda voice, path, **f: night.dialled.append(f) or {"sid": "CA1"})
    return night


def stages(rows):
    return [r["status"] for i, r in enumerate(rows) if i == 0 or r["status"] != rows[i - 1]["status"]]


def callback(kind, index, incident, token="secret", **params):
    params.setdefault("AccountSid", VOICE["sid"])
    query = urlencode({"t": incident, "i": index})
    url = f"{API}/voice/{kind}?{query}"
    data = url + "".join(k + params[k] for k in sorted(params))
    signature = base64.b64encode(hmac.new(token.encode(), data.encode(), hashlib.sha1).digest()).decode()
    return demo.route({"routeKey": f"POST /voice/{kind}", "rawPath": f"/voice/{kind}", "rawQueryString": query,
                       "requestContext": {"domainName": API[8:]}, "headers": {"x-twilio-signature": signature},
                       "isBase64Encoded": True, "body": base64.b64encode(urlencode(params).encode()).decode()}, None)


def test_off_keeps_fixed_call_stage(night, monkeypatch):
    monkeypatch.delenv("CALLS", raising=False)
    rows, call = night.run()
    assert stages(rows) == ["Baseline", "Watch", "Act", "Call", "Recovery", "Baseline"]
    assert sum(r["status"] == "Call" for r in rows) == 14 and "callState" not in call


def test_fake_chain_nobody_answers(night, monkeypatch):
    monkeypatch.setenv("CALLS", "fake")
    rows, call = night.run()
    assert stages(rows) == ["Baseline", "Watch", "Act", "Call", "Recovery", "Baseline"]
    assert call["callState"] == "exhausted" and call["callMode"] == "fake"
    assert [(c["name"], c["status"]) for c in call["calls"]] == [
        ("Rahul", "no-answer"), ("Meera", "no-answer"), ("Neighbour", "no-answer")]
    assert "acknowledgedAt" not in call


def test_fake_chain_second_contact_answers_in_app(night, monkeypatch):
    monkeypatch.setenv("CALLS", "fake")

    def meera_answers(n):
        state = demo.row(n.table, n.stamps.get("Call", "-"))
        if state.get("callIndex") == 1:
            assert demo.answer({"body": n.stamps["Call"]})["statusCode"] == 200
            return True
    night.hooks.append(meera_answers)
    rows, call = night.run()
    assert call["callState"] == "acknowledged" and call["ackBy"] == "Meera" and call["ackVia"] == "app"
    assert [c["status"] for c in call["calls"]] == ["no-answer", "answered"]
    assert demo.answer({"body": night.stamps["Call"]})["statusCode"] == 200   # repeat is harmless
    assert acknowledge({"body": night.stamps["Call"]}, None)["statusCode"] == 409  # legacy path stays out
    assert stages(rows)[-2:] == ["Recovery", "Baseline"]


def test_occupant_awake_skips_every_call(phone):
    def wake(n):
        if "Act" in n.stamps:
            n.table.update_item(Key=demo.key(n.stamps["Act"]), UpdateExpression="SET awakeAt = :t",
                                ExpressionAttributeValues={":t": n.stamps["Act"]})
            return True
    phone.hooks.append(wake)
    rows, call = phone.run()
    assert call["callState"] == "skipped" and phone.dialled == []
    assert "Call" not in stages(rows)  # the timeline shows the suppressed Call stage as Act


def test_twilio_chain_with_signed_callbacks(phone):
    def callbacks(n):
        state = demo.row(n.table, n.stamps.get("Call", "-"))
        if state.get("callIndex") == 0 and len(n.dialled) == 1:
            incident = n.stamps["Call"]
            assert callback("status", 0, incident, token="wrong", CallStatus="no-answer")["statusCode"] == 403
            assert callback("status", 0, incident, CallStatus="no-answer")["statusCode"] == 204
        elif state.get("callIndex") == 1:
            incident = n.stamps["Call"]
            reply = callback("gather", 1, incident, Digits="1")
            assert "धन्यवाद" in reply["body"]
            assert callback("status", 1, incident, CallStatus="completed")["statusCode"] == 204  # late, ignored
            assert callback("status", 0, incident, CallStatus="no-answer")["statusCode"] == 204  # replay, ignored
            return True
    phone.hooks.append(callbacks)
    rows, call = phone.run()
    assert [d["To"] for d in phone.dialled] == ["+919000000001", "+919000000002"]
    assert all(d["From"] == VOICE["from"] and "/voice/status?" in d["StatusCallback"] for d in phone.dialled)
    assert "/voice/gather?" in phone.dialled[1]["Twiml"] and "&amp;i=1" in phone.dialled[1]["Twiml"]
    assert call["callState"] == "acknowledged" and call["ackBy"] == "Meera" and call["ackVia"] == "phone"
    assert [c["status"] for c in call["calls"]] == ["no-answer", "answered"]
    assert "+91" not in history({}, None)["body"]   # numbers never reach the dashboard


def test_twilio_answered_without_pressing_one_moves_on(phone):
    def no_key(n):
        state = demo.row(n.table, n.stamps.get("Call", "-"))
        index = state.get("callIndex")
        if state.get("callState") == "calling" and len(n.dialled) == index + 1:
            callback("gather", index, n.stamps["Call"], Digits="5")
            callback("status", index, n.stamps["Call"], CallStatus="completed")
    phone.hooks.append(no_key)
    rows, call = phone.run()
    assert call["callState"] == "exhausted" and len(phone.dialled) == 3
    assert [c["status"] for c in call["calls"]] == ["no-key"] * 3


def test_daily_limit_stops_dialling(phone):
    phone.table.put_item(Item={"deviceId": "call-budget", "timestamp": demo.iso(phone.t)[:10],
                               "calls": demo.DAILY_CALLS})
    rows, call = phone.run()
    assert phone.dialled == [] and call["callState"] == "exhausted"
    assert [c["status"] for c in call["calls"]] == ["failed"] * 3


def test_silent_twilio_hits_watchdog_and_stage_cap(phone):
    rows, call = phone.run()
    # No callbacks at all: Rahul fails at the 150 s watchdog, Meera is still ringing at the 240 s cap.
    assert call["callState"] == "ended" and [c["status"] for c in call["calls"]] == ["failed", "canceled"]
    assert sum(r["status"] == "Call" for r in rows) <= demo.HOLD // 2 + 5
    assert stages(rows)[-2:] == ["Recovery", "Baseline"]


def test_callbacks_refused_when_calls_are_not_twilio(night, monkeypatch):
    monkeypatch.setenv("CALLS", "fake")
    assert callback("status", 0, "2026-01-01T00:00:00Z", CallStatus="no-answer")["statusCode"] == 403
    assert demo.route({"routeKey": "GET /other"}, None)["statusCode"] == 404


def test_real_calls_require_explicit_choice(phone):
    assert demo.request_mode({}) is None
    assert demo.request_mode({"body":"fake"}) == "fake"
    assert demo.request_mode({"body":"confirm-real-calls"}) == "twilio"
    assert demo.start({},None)["statusCode"] == 409


def test_stop_requests_hangup_and_invalidates_live_callbacks(phone, monkeypatch):
    requests = []
    monkeypatch.setattr(demo,"twilio",lambda voice,path,**fields: requests.append((path,fields)) or {"sid":"CA1"})
    control = demo.reserve(phone.table,"replay","twilio",phone.t)
    incident = phone.publish(2700,"Call")
    demo.begin(phone.table,incident,phone.t,control)
    demo.begin(phone.table,incident,phone.t,control)
    assert demo.arm({"body":"off"})["statusCode"] == 200
    callback("status",0,incident,CallStatus="completed")
    assert [path for path,_ in requests] == ["Calls.json","Calls/CA1.json"]
    assert demo.row(phone.table,incident)["callState"] == "ended"
    assert "CA1" not in history({},None)["body"]


def test_phone_free_replay_on_twilio_stack(phone):
    control = demo.reserve(phone.table,"replay","fake",phone.t)
    demo.night(phone.table,phone.publish,phone.sleep,phone.clock,control)
    assert not phone.dialled
    assert demo.row(phone.table,phone.stamps["Call"])["callMode"] == "fake"
