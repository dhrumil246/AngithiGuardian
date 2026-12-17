"""Checks for the CO logic and the escalation contact order. Run: python -m pytest backend/tests (or python backend/tests/test_logic.py)."""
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
