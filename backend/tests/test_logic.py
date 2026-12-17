"""Checks for the CO logic and the escalation contact order. Run: python -m pytest backend/tests (or python backend/tests/test_logic.py)."""
import os
import sys

os.environ.setdefault("AWS_DEFAULT_REGION", "ap-south-1")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from common import minutes_to_danger, room_state, split_device_id, state_from_ppm  # noqa: E402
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
