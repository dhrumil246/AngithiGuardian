"""CO levels and room logic shared by every Lambda. Mirrors web/src/levels.ts: change both together."""
import json
import os
import time
import urllib.request

import boto3

WATCH_PPM = 35
ACT_PPM = 70
CALL_PPM = 150
OFFLINE_AFTER_S = 10 * 60

dynamodb = boto3.resource("dynamodb")
readings = dynamodb.Table(os.environ.get("READINGS_TABLE", "readings"))
events = dynamodb.Table(os.environ.get("EVENTS_TABLE", "events"))
house = dynamodb.Table(os.environ.get("HOUSE_TABLE", "house"))


def state_from_ppm(ppm: float) -> str:
    if ppm >= CALL_PPM:
        return "danger"
    if ppm >= ACT_PPM:
        return "act"
    if ppm >= WATCH_PPM:
        return "watch"
    return "safe"


DEVICE_STATUS = ("warming", "fault", "test")


def room_state(ppm: float, status: str | None) -> str:
    """State from the reading, unless the device says it is warming up, faulty or self-testing.
    A real act or danger reading still wins over warming and test; a fault has no trustworthy reading."""
    state = state_from_ppm(ppm)
    if status in DEVICE_STATUS and (status == "fault" or state in ("safe", "watch")):
        return status
    return state


def minutes_to_danger(trend: list[float]) -> int | None:
    """Minutes until CALL_PPM from a straight-line fit of the last 5 per-minute readings."""
    pts = trend[-5:]
    n = len(pts)
    if n < 2:
        return None
    mx = (n - 1) / 2
    my = sum(pts) / n
    den = sum((x - mx) ** 2 for x in range(n))
    slope = sum((x - mx) * (y - my) for x, y in enumerate(pts)) / den
    last = pts[-1]
    if slope <= 0 or last >= CALL_PPM:
        return None
    return int(-(-(CALL_PPM - last) // slope))  # ceil


def dose_ppm_minutes(trend: list[float]) -> float:
    """Night's exposure: sum of per-minute readings (ppm x minutes)."""
    return float(sum(trend))


def split_device_id(device_id: str) -> tuple[str, str]:
    """Thing name is '<houseId>-<roomId>'."""
    house_id, _, room_id = device_id.partition("-")
    if not house_id or not room_id:
        raise ValueError(f"bad device id {device_id!r}, expected <houseId>-<roomId>")
    return house_id, room_id


def now_ms() -> int:
    return int(time.time() * 1000)


def log_event(house_id: str, room_id: str, kind: str, detail: str) -> None:
    events.put_item(Item={
        "houseId": house_id,
        "sk": f"{now_ms()}#{room_id}",
        "roomId": room_id,
        "kind": kind,
        "detail": detail,
        "ttl": int(time.time()) + 30 * 86400,
    })


def telegram(text: str) -> bool:
    """Fallback alert channel. Returns False when not configured or on failure."""
    token, chat = os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat:
        return False
    body = json.dumps({"chat_id": chat, "text": text}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", body, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status == 200
    except OSError:
        return False
