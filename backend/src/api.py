"""Dashboard API behind API Gateway (HTTP API, Cognito JWT authorizer).

The caller's house, member name and role come from admin-set Cognito attributes (custom:house, custom:member,
custom:role) that users cannot change, never from the request.
  GET  /house                     the house, every room and member, in the shape web/src/types.ts expects
  POST /rooms/{roomId}/vent       open the room's window vent through its device shadow
  POST /rooms/{roomId}/ack        "I'm going to the room": stops further calls
  POST /rooms/{roomId}/selftest   run the device self-test now
  POST /me/presence               {"home": true|false}
"""
import json

from common import OFFLINE_AFTER_S, house, log_event, now_ms
from escalate import iot_data, load

DEVICE_DID = [
    {"label": "Woke the room in Hindi", "detail": "“उठिए! कमरे में ज़हरीली गैस है”", "status": "done"},
    {"label": "Opened the window", "detail": "Confirmed by the flap switch", "status": "done"},
    {"label": "Turned the fan on and the heater off", "status": "done"},
]


def reply(status: int, body) -> dict:
    return {"statusCode": status, "headers": {"content-type": "application/json"}, "body": json.dumps(body, default=float)}


def room_view(room_id: str, r: dict, me: str) -> dict:
    now = now_ms()
    last_seen = int(r.get("lastSeen", 0))
    state = r.get("state", "warming")
    if not last_seen or now - last_seen > OFFLINE_AFTER_S * 1000:
        state = "offline"
    ago = (now - last_seen) // 1000 if last_seen else None
    sleepers = list(r.get("sleepers", []))
    did = []
    if r.get("acted") and state in ("act", "danger"):
        first = sleepers[0] if sleepers else "Nobody"
        did = DEVICE_DID + [{"label": f"{first} pressed “I’m awake”" if r.get("ackAt") else f"{first} has not pressed “I’m awake”",
                             "status": "done" if r.get("ackAt") else "waiting"}]
    mins = r.get("minsToDanger")
    note = {"watch": f"Unsafe in about {int(mins)} min" if mins else "CO rising",
            "act": "Window opened, fan on, heater off", "danger": "Calling family now",
            "offline": "No data from the device. Not counted as safe."}.get(state, r.get("note", ""))
    return {
        "id": room_id, "name": r.get("name", room_id), "sleepers": sleepers, "isYou": me in sleepers,
        "state": state, "ppm": None if state in ("offline", "fault", "warming") else float(r.get("ppm", 0)),
        "trend": [float(x) for x in r.get("trend", [])], "note": note,
        "door": r.get("door", "closed"), "angithi": r.get("angithi", "off"), "vent": r.get("vent", "closed"),
        "fan": bool(r.get("fan")), "heater": bool(r.get("heater")),
        "lastSeen": "never" if ago is None else (f"{ago} s ago" if ago < 120 else f"{ago // 60} min ago"),
        "health": r.get("health", []), "lastSelfTest": r.get("lastSelfTest", "Not run yet"),
        "deviceDid": did, "alerted": r.get("alerted", []),
    }


def get_house(house_id: str, me: str) -> dict:
    meta, rooms, members = load(house_id)
    if not meta and not rooms:
        return reply(404, {"message": "No house is set up for this account yet"})
    return reply(200, {
        "name": meta.get("name", "Your house"),
        "tonightRisk": meta.get("tonightRisk", "low"),
        "outsideC": float(meta.get("outsideC", 0)),
        "rooms": [room_view(rid, r, me) for rid, r in rooms.items()],
        "members": [{"name": m["sk"][7:], "home": bool(m.get("home")), "room": m.get("roomId")} for m in members],
    })


def shadow(house_id: str, room_id: str, desired: dict) -> None:
    iot_data().update_thing_shadow(thingName=f"{house_id}-{room_id}",
                                   payload=json.dumps({"state": {"desired": desired}}).encode())


def handler(event, _context):
    claims = event["requestContext"]["authorizer"]["jwt"]["claims"]
    house_id = claims.get("custom:house")
    # Both attributes are admin-set and not writable by the user (see UserPoolClient.WriteAttributes).
    me = claims.get("custom:member")
    if not house_id or not me:
        return reply(403, {"message": "This account is not linked to a house member"})

    route = event["routeKey"]
    room_id = (event.get("pathParameters") or {}).get("roomId", "")
    key = {"houseId": house_id, "sk": f"room#{room_id}"}
    if room_id and "Item" not in house.get_item(Key=key):
        return reply(404, {"message": "No such room in your house"})

    if route == "GET /house":
        return get_house(house_id, me)
    if route == "POST /rooms/{roomId}/vent":
        shadow(house_id, room_id, {"vent": "open"})
        log_event(house_id, room_id, "vent", f"{me} opened the window vent from the app")
        return reply(202, {"ok": True})
    if route == "POST /rooms/{roomId}/ack":
        house.update_item(Key=key, UpdateExpression="SET ackAt = :t, ackBy = :m",
                          ExpressionAttributeValues={":t": now_ms(), ":m": me})
        log_event(house_id, room_id, "ack", f"{me} is going to the room")
        return reply(200, {"ok": True})
    if route == "POST /rooms/{roomId}/selftest":
        shadow(house_id, room_id, {"selftest": now_ms()})
        return reply(202, {"ok": True})
    if route == "POST /me/presence":
        home = bool(json.loads(event.get("body") or "{}").get("home"))
        try:
            house.update_item(Key={"houseId": house_id, "sk": f"member#{me}"}, UpdateExpression="SET home = :h",
                              ConditionExpression="attribute_exists(sk)", ExpressionAttributeValues={":h": home})
        except house.meta.client.exceptions.ConditionalCheckFailedException:
            return reply(404, {"message": "You are not a member of this house"})
        return reply(200, {"home": home})
    return reply(404, {"message": "Unknown route"})
