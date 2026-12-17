"""CO levels and room logic shared by every Lambda. Mirrors web/src/levels.ts: change both together."""
import json
import os
import time
import urllib.parse
import urllib.request

import boto3
from boto3.dynamodb.conditions import Key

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
    A reading at Act or above always wins, so no device status can hide an alarm."""
    state = state_from_ppm(ppm)
    if status in DEVICE_STATUS and state in ("safe", "watch"):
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


def metric(name: str, value: float, dims: dict | None = None) -> None:
    """A CloudWatch metric through the embedded metric format: one log line, no API call, nothing to fail."""
    dims = dims or {}
    print(json.dumps({"_aws": {"Timestamp": now_ms(), "CloudWatchMetrics": [{
        "Namespace": "AngithiGuardian", "Dimensions": [list(dims)], "Metrics": [{"Name": name, "Unit": "None"}]}]},
        name: value, **dims}))


def log_event(house_id: str, room_id: str, kind: str, detail: str) -> None:
    events.put_item(Item={
        "houseId": house_id,
        "sk": f"{now_ms()}#{room_id}",
        "roomId": room_id,
        "kind": kind,
        "detail": detail,
        "ttl": int(time.time()) + 30 * 86400,
    })


def telegram(text: str, house_id: str | None = None) -> bool:
    """Fallback alert channel. Each house can set its own chat (telegramChatId on its meta item);
    the stack-wide TELEGRAM_CHAT_ID is only for a single-family deploy. Returns False when not sent."""
    token, chat = os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if house_id:
        meta = house.get_item(Key={"houseId": house_id, "sk": "meta"}).get("Item") or {}
        chat = meta.get("telegramChatId") or chat
    if not token or not chat:
        return False
    body = json.dumps({"chat_id": chat, "text": text}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", body, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status == 200
    except OSError:
        return False


# ---------- Web Push ----------
# Only real browser push services: a signed-in user must not make our Lambdas POST to any URL they like.
PUSH_HOSTS = ("fcm.googleapis.com", "updates.push.services.mozilla.com", ".push.apple.com", ".notify.windows.com")


def push_endpoint_ok(endpoint: str) -> bool:
    # Refuse anything a different URL parser could read another way: userinfo, backslashes, ports, spaces.
    if len(endpoint) > 1024 or any(c in endpoint for c in "@\\ \t\r\n") or not endpoint.isprintable():
        return False
    u = urllib.parse.urlsplit(endpoint)
    host = u.hostname or ""
    if u.scheme != "https" or u.port is not None or u.netloc != host:
        return False
    return any(host == h or (h.startswith(".") and host.endswith(h)) for h in PUSH_HOSTS)


def push(house_id: str, title: str, body: str, url: str = "/") -> int:
    """Notify every phone in the house that turned alerts on. Returns how many got it."""
    key = os.environ.get("VAPID_PRIVATE_KEY")
    if not key:
        return 0
    from pywebpush import WebPushException, webpush  # imported here so tests and other paths need no crypto libs

    items = house.query(KeyConditionExpression=Key("houseId").eq(house_id))["Items"]
    members = {i["sk"][7:] for i in items if i["sk"].startswith("member#")}
    sent = 0
    for s in (i for i in items if i["sk"].startswith("push#")):
        if s.get("member") not in members:  # removed from the house: stop alerting that phone
            house.delete_item(Key={"houseId": house_id, "sk": s["sk"]})
            continue
        try:
            webpush(json.loads(s["sub"]), json.dumps({"title": title, "body": body, "url": url}),
                    vapid_private_key=key, vapid_claims={"sub": os.environ["VAPID_SUBJECT"]},
                    ttl=600, timeout=5, headers={"Urgency": "high"})
            sent += 1
        except WebPushException as e:
            if e.response is not None and e.response.status_code in (404, 410):  # phone unsubscribed
                house.delete_item(Key={"houseId": house_id, "sk": s["sk"]})
            else:
                print(json.dumps({"push_error": str(e)}))
        except Exception as e:  # noqa: BLE001 a bad subscription or a slow push service must never stop an alarm
            print(json.dumps({"push_error": repr(e)}))
    return sent


# ---------- weather ----------
def night_risk(temps: list[float], winds: list[float]) -> str:
    """Cold, still nights are when families shut the room with the angithi inside."""
    low, wind = min(temps), sum(winds) / len(winds)
    if low <= 8 and wind <= 10:
        return "high"
    if low <= 12:
        return "medium"
    return "low"
