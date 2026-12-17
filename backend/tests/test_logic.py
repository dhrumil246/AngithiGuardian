"""Checks for the CO logic and the escalation contact order. Run: python -m pytest backend/tests (or python backend/tests/test_logic.py)."""
import json
import os
import sys

os.environ.setdefault("AWS_DEFAULT_REGION", "ap-south-1")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from common import minutes_to_danger, night_risk, push_endpoint_ok, room_state, split_device_id, state_from_ppm  # noqa: E402
from escalate import contacts, room_title  # noqa: E402


def test_levels_match_dashboard():
    assert [state_from_ppm(p) for p in (0, 34.9, 35, 69, 70, 149, 150, 400)] == [
        "safe", "safe", "watch", "watch", "act", "act", "danger", "danger"]


def test_device_status_overrides_only_quiet_readings():
    assert room_state(10, "warming") == "warming"
    assert room_state(40, "test") == "test"
    assert room_state(90, "test") == "act"         # a real alarm beats the self-test
    assert room_state(0, "fault") == "fault"
    assert room_state(160, "fault") == "danger"    # nothing hides an alarm
    assert room_state(10, None) == "safe"
    assert room_state(10, "bogus") == "safe"


def test_minutes_to_danger():
    assert minutes_to_danger([10, 20, 30, 40, 50]) == 10  # +10/min, 100 ppm to go
    assert minutes_to_danger([50, 40, 30]) is None        # falling
    assert minutes_to_danger([160, 170]) is None          # already past danger
    assert minutes_to_danger([12]) is None                 # not enough points


def test_device_id():
    assert split_device_id("sharma-papa") == ("sharma", "papa")
    try:
        split_device_id("nohyphen")
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")


def test_call_order_away_members_then_neighbour():
    members = [
        {"sk": "member#Papa", "home": True, "phone": "+911"},
        {"sk": "member#Rahul", "home": False, "phone": "+912"},
        {"sk": "member#Priya", "home": False, "phone": "+913"},
    ]
    meta = {"neighbourName": "Sharma ji", "neighbourPhone": "+914"}
    assert [c["name"] for c in contacts(meta, members)] == ["Rahul", "Priya", "Sharma ji"]


def test_room_title():
    assert room_title("Papa and Mummy") == "Papa and Mummy’s room"
    assert room_title("Dadi’s room") == "Dadi’s room"
    assert room_title("Kitchen") == "Kitchen"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("all checks passed")


def test_push_only_to_real_push_services():
    assert push_endpoint_ok("https://fcm.googleapis.com/fcm/send/abc")
    assert push_endpoint_ok("https://web.push.apple.com/QK1")
    assert push_endpoint_ok("https://updates.push.services.mozilla.com/wpush/v2/x")
    assert not push_endpoint_ok("http://fcm.googleapis.com/fcm/send/abc")       # not https
    assert not push_endpoint_ok("https://evil.example/fcm.googleapis.com")      # host is what counts
    assert not push_endpoint_ok("https://push.apple.com.evil.example/x")
    assert not push_endpoint_ok("https://169.254.169.254/latest/meta-data")


def test_night_risk():
    assert night_risk([6, 5, 4], [3, 4, 5]) == "high"      # cold and still
    assert night_risk([6, 5, 4], [20, 25, 30]) == "medium"  # cold but windy
    assert night_risk([15, 14, 16], [2, 2, 2]) == "low"


def _event(route, body=None, role="member", room=""):
    return {"routeKey": route, "body": body, "pathParameters": {"roomId": room} if room else None,
            "requestContext": {"authorizer": {"jwt": {"claims": {
                "custom:house": "sharma", "custom:member": "Rahul", "custom:role": role}}}}}


def test_api_guards(monkeypatch):
    import api

    class FakeTable:
        def get_item(self, Key):
            return {"Item": {}}
    monkeypatch.setattr(api, "house", FakeTable())
    assert api.handler(_event("POST /rooms", '{"name": "Dadi"}'), None)["statusCode"] == 403          # admins only
    assert api.handler(_event("POST /rooms/{roomId}/heater", None, room="papa"), None)["statusCode"] == 403
    assert api.handler(_event("POST /me/push", "not json"), None)["statusCode"] == 400
    assert api.handler(_event("POST /me/push", '{"subscription": {"endpoint": "https://evil.example/x", '
                                               '"keys": {"p256dh": "a", "auth": "b"}}}'), None)["statusCode"] == 400


def test_push_endpoint_rejects_parser_tricks():
    assert not push_endpoint_ok("https://evil.example@fcm.googleapis.com/x")
    assert not push_endpoint_ok("https://fcm.googleapis.com\\@evil.example/x")
    assert not push_endpoint_ok("https://fcm.googleapis.com:8443/x")
    assert not push_endpoint_ok("https://fcm.googleapis.com/x y")


class FakeHouse:
    """Just enough of a DynamoDB table for the handlers."""
    def __init__(self, items):
        self.items = {(i["houseId"], i["sk"]): dict(i) for i in items}
        self.updates = []

    def get_item(self, Key):
        item = self.items.get((Key["houseId"], Key["sk"]))
        return {"Item": item} if item else {}

    def update_item(self, **kw):
        self.updates.append(kw)

    def put_item(self, **kw):
        pass


def test_danger_starts_calling_even_if_push_breaks(monkeypatch):
    import ingest

    house = FakeHouse([{"houseId": "sharma", "sk": "room#papa", "state": "act", "name": "Papa"}])
    started = []

    class Sfn:
        class exceptions:
            class ExecutionAlreadyExists(Exception):
                pass

        def start_execution(self, **kw):
            started.append(kw)
            return {"executionArn": "arn:run"}

    def broken_push(*a, **k):
        raise RuntimeError("push service down")

    monkeypatch.setattr(ingest, "house", house)
    monkeypatch.setattr(ingest, "readings", house)
    monkeypatch.setattr(ingest, "sfn", Sfn())
    monkeypatch.setattr(ingest, "push", broken_push)
    monkeypatch.setattr(ingest, "log_event", lambda *a: None)
    monkeypatch.setenv("ESCALATION_ARN", "arn:sm")
    try:
        ingest.handler({"deviceId": "sharma-papa", "ppm": 180}, None)
    except RuntimeError:
        pass
    assert len(started) == 1 and started[0]["name"].startswith("sharma-papa-")


def test_warming_reading_does_not_end_an_alarm(monkeypatch):
    import ingest

    house = FakeHouse([{"houseId": "sharma", "sk": "room#papa", "state": "danger", "escalation": "arn:run",
                        "ackAt": 5, "actSince": 1, "lastEscalationAt": 1}])
    monkeypatch.setattr(ingest, "house", house)
    monkeypatch.setattr(ingest, "readings", house)
    monkeypatch.setattr(ingest, "log_event", lambda *a: None)
    monkeypatch.setattr(ingest, "push", lambda *a, **k: 0)
    ingest.handler({"deviceId": "sharma-papa", "ppm": 0, "status": "warming"}, None)
    values = house.updates[-1]["ExpressionAttributeValues"]
    assert ":escalation" not in values and ":ackAt" not in values  # alarm and acknowledgement left alone


def test_escalation_retries_the_list_and_covers_an_empty_one(monkeypatch):
    import escalate

    sent = []
    meta = {}
    room = {"state": "danger", "ppm": 160, "name": "Papa"}
    monkeypatch.setattr(escalate, "set_alerted", lambda *a: None)
    monkeypatch.setattr(escalate, "log_event", lambda *a: None)
    monkeypatch.setattr(escalate, "telegram", lambda text, h=None: sent.append(text) or True)
    monkeypatch.setattr(escalate, "push", lambda *a, **k: 0)
    monkeypatch.setattr(escalate, "place_call", lambda phone, msg, who: "Calling now")

    away = [{"sk": "member#Rahul", "home": False, "phone": "+911"}]
    monkeypatch.setattr(escalate, "load", lambda h: (meta, {"papa": room}, away))
    out = escalate.call({"houseId": "sharma", "roomId": "papa", "index": 1, "round": 0})
    assert out["done"] is False and out["round"] == 1 and out["index"] == 1  # list ran out, still danger: again

    home = [{"sk": "member#Papa", "home": True}]
    monkeypatch.setattr(escalate, "load", lambda h: (meta, {"papa": room}, home))
    out = escalate.call({"houseId": "sharma", "roomId": "papa", "index": 0, "round": 1})
    assert out["done"] is True and sent  # nobody to call: Telegram still goes out


def test_template_parses_with_pyyaml():
    """SAM CLI reads the template with PyYAML, which is stricter than cfn-lint (e.g. '?' in cron)."""
    import yaml

    class Loader(yaml.SafeLoader):
        pass

    Loader.add_multi_constructor("!", lambda loader, suffix, node: None)
    template = yaml.load(open(os.path.join(os.path.dirname(__file__), "..", "template.yaml")), Loader=Loader)
    assert "EscalationStateMachine" in template["Resources"]


def test_metric_line_is_valid_emf(capsys):
    from common import metric

    metric("CO", 41.5, {"House": "sharma", "Room": "papa"})
    line = json.loads(capsys.readouterr().out)
    assert line["CO"] == 41.5 and line["_aws"]["CloudWatchMetrics"][0]["Dimensions"] == [["House", "Room"]]
