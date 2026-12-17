"""Dashboard API behind API Gateway (HTTP API, Cognito JWT authorizer).

The caller's house, member name and role come from admin-set Cognito attributes (custom:house, custom:member,
custom:role) that users cannot change, never from the request.
  GET  /house                     the house, every room and member, in the shape web/src/types.ts expects
  POST /rooms/{roomId}/vent       open the room's window vent through its device shadow
  POST /rooms/{roomId}/ack        "I'm going to the room": stops further calls
  POST /rooms/{roomId}/selftest   run the device self-test now
  POST /me/presence               {"home": true|false}
  POST /me/push                   {"subscription": PushSubscription JSON}: alerts on this phone
  GET  /events                    the alerts inbox, newest first
  POST /rooms/{roomId}/fan        run the room's fan for 10 minutes
  POST /rooms/{roomId}/heater     admin: give the heater its power back after an alarm
  POST /rooms                     admin: {"name", "sleepers"}: register a device, returns its secrets.h
"""
import hashlib
import json
import os
import re
import urllib.request

from boto3.dynamodb.conditions import Key

from common import OFFLINE_AFTER_S, events, house, log_event, now_ms, push_endpoint_ok
from escalate import acknowledge, iot, iot_data, load

ROOT_CA_URL = "https://www.amazontrust.com/repository/AmazonRootCA1.pem"
_root_ca = None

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
    silent = not last_seen or now - last_seen > OFFLINE_AFTER_S * 1000
    # A device that goes silent mid-alarm keeps the room in its alarm state: silence is never good news.
    if silent and not (state in ("act", "danger") and (r.get("escalation") or r.get("acted"))):
        state = "offline"
    ago = (now - last_seen) // 1000 if last_seen else None
    sleepers = list(r.get("sleepers", []))
    did = []
    if r.get("acted") and state in ("act", "danger"):
        first = sleepers[0] if sleepers else "Nobody"
        awake = bool(r.get("awakeAt"))  # only the device's own button counts here, not "I'm going" from the app
        did = DEVICE_DID + [{"label": f"{first} pressed “I’m awake”" if awake else f"{first} has not pressed “I’m awake”",
                             "status": "done" if awake else "waiting"}]
    mins = r.get("minsToDanger")
    note = {"watch": f"Unsafe in about {int(mins)} min" if mins else "CO rising",
            "act": "Window opened, fan on, heater off", "danger": "Calling family now",
            "offline": "No data from the device. Not counted as safe."}.get(state, r.get("note", ""))
    if silent and state in ("act", "danger"):
        note = "The device went silent during the alarm. Go to the room."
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


def get_house(house_id: str, me: str, admin: bool) -> dict:
    meta, rooms, members = load(house_id)
    if not meta and not rooms:
        return reply(404, {"message": "No house is set up for this account yet"})
    return reply(200, {
        "name": meta.get("name", "Your house"),
        "tonightRisk": meta.get("tonightRisk", "low"),
        "outsideC": float(meta.get("outsideC", 0)),
        "rooms": [room_view(rid, r, me) for rid, r in rooms.items()],
        "members": [{"name": m["sk"][7:], "home": bool(m.get("home")), "room": m.get("roomId"), "phone": m.get("phone", "")}
                    for m in members],
        "me": me, "admin": admin, "pushKey": os.environ.get("VAPID_PUBLIC_KEY", ""),
    })


def get_events(house_id: str) -> dict:
    page = events.query(KeyConditionExpression=Key("houseId").eq(house_id), ScanIndexForward=False, Limit=60)
    return reply(200, [{"at": int(e["sk"].split("#")[0]), "roomId": e.get("roomId", ""), "kind": e.get("kind", ""),
                        "detail": e.get("detail", "")} for e in page["Items"]])


def save_push(house_id: str, me: str, body: dict) -> dict:
    sub = body.get("subscription") or {}
    endpoint = str(sub.get("endpoint", ""))
    keys = sub.get("keys") or {}
    if not push_endpoint_ok(endpoint) or not keys.get("p256dh") or not keys.get("auth"):
        return reply(400, {"message": "That browser’s alert subscription was not accepted"})
    sk = "push#" + hashlib.sha256(endpoint.encode()).hexdigest()[:24]
    clean = {"endpoint": endpoint, "keys": {"p256dh": str(keys["p256dh"]), "auth": str(keys["auth"])}}
    house.put_item(Item={"houseId": house_id, "sk": sk, "member": me, "sub": json.dumps(clean)})
    return reply(201, {"ok": True})


def secrets_h(thing: str, cert: dict) -> str:
    global _root_ca
    if _root_ca is None:
        with urllib.request.urlopen(ROOT_CA_URL, timeout=5) as r:
            _root_ca = r.read().decode().strip()
    host = iot.describe_endpoint(endpointType="iot:Data-ATS")["endpointAddress"]
    return (f'#pragma once\n// Device secrets for {thing}. Keep this file private: never commit or share it.\n'
            f'#define THING_NAME "{thing}"\n#define MQTT_HOST "{host}"\n'
            f'static const char AWS_ROOT_CA[] = R"({_root_ca})";\n'
            f'static const char DEVICE_CERT[] = R"({cert["certificatePem"].strip()})";\n'
            f'static const char DEVICE_KEY[] = R"({cert["keyPair"]["PrivateKey"].strip()})";\n')


def add_room(house_id: str, me: str, body: dict) -> dict:
    name = str(body.get("name", "")).strip()[:40]
    sleepers = [re.sub(r"[#]", "", str(x)).strip()[:30] for x in body.get("sleepers", [])][:6]
    sleepers = [x for x in sleepers if x]
    if not name:
        return reply(400, {"message": "Give the room a name"})
    _, rooms, members = load(house_id)
    base = re.sub(r"[^a-z0-9]", "", name.lower())[:16] or "room"
    room_id, n = base, 2
    while room_id in rooms:
        room_id, n = f"{base}{n}", n + 1
    thing = f"{house_id}-{room_id}"
    # The device's certificate is created here and its private key leaves AWS only in this reply, to the admin.
    iot.create_thing(thingName=thing)
    cert = iot.create_keys_and_certificate(setAsActive=True)
    iot.attach_policy(policyName=os.environ["DEVICE_POLICY"], target=cert["certificateArn"])
    iot.attach_thing_principal(thingName=thing, principal=cert["certificateArn"])
    house.put_item(Item={"houseId": house_id, "sk": f"room#{room_id}", "name": name, "sleepers": sleepers,
                         "state": "warming"}, ConditionExpression="attribute_not_exists(sk)")
    known = {m["sk"][7:] for m in members}
    for person in sleepers:
        if person not in known:
            house.put_item(Item={"houseId": house_id, "sk": f"member#{person}", "home": True, "order": 50, "roomId": room_id})
    log_event(house_id, room_id, "setup", f"{me} added {name}")
    return reply(201, {"roomId": room_id, "thing": thing, "secrets": secrets_h(thing, cert)})


def shadow(house_id: str, room_id: str, desired: dict) -> None:
    iot_data().update_thing_shadow(thingName=f"{house_id}-{room_id}",
                                   payload=json.dumps({"state": {"desired": desired}}).encode())


def handler(event, _context):
    claims = event["requestContext"]["authorizer"]["jwt"]["claims"]
    house_id = claims.get("custom:house")
    # Both attributes are admin-set and not writable by the user (see UserPoolClient.WriteAttributes).
    me = claims.get("custom:member")
    admin = claims.get("custom:role") == "admin"
    if not house_id or not me or "-" in house_id:
        return reply(403, {"message": "This account is not linked to a house member"})

    route = event["routeKey"]
    room_id = (event.get("pathParameters") or {}).get("roomId", "")
    key = {"houseId": house_id, "sk": f"room#{room_id}"}
    if room_id and "Item" not in house.get_item(Key=key):
        return reply(404, {"message": "No such room in your house"})

    try:
        body = json.loads(event.get("body") or "{}")
    except ValueError:
        body = None
    if not isinstance(body, dict):
        return reply(400, {"message": "The request body must be a JSON object"})
    if route == "GET /house":
        return get_house(house_id, me, admin)
    if route == "GET /events":
        return get_events(house_id)
    if route == "POST /me/push":
        return save_push(house_id, me, body)
    if route == "POST /rooms/{roomId}/fan":
        shadow(house_id, room_id, {"fan": "on"})
        log_event(house_id, room_id, "fan", f"{me} turned the fan on from the app")
        return reply(202, {"ok": True})
    if route in ("POST /rooms/{roomId}/heater", "POST /rooms") and not admin:
        return reply(403, {"message": "Only the family admin can do this"})
    if route == "POST /rooms/{roomId}/heater":
        shadow(house_id, room_id, {"heater": "on"})
        log_event(house_id, room_id, "heater", f"{me} asked the device to turn the heater back on")
        return reply(202, {"ok": True})
    if route == "POST /rooms":
        return add_room(house_id, me, body)
    if route == "POST /rooms/{roomId}/vent":
        shadow(house_id, room_id, {"vent": "open"})
        log_event(house_id, room_id, "vent", f"{me} opened the window vent from the app")
        return reply(202, {"ok": True})
    if route == "POST /rooms/{roomId}/ack":
        acknowledge(house_id, room_id, me, "Calls stopped")
        log_event(house_id, room_id, "ack", f"{me} is going to the room")
        return reply(200, {"ok": True})
    if route == "POST /rooms/{roomId}/selftest":
        shadow(house_id, room_id, {"selftest": now_ms()})
        return reply(202, {"ok": True})
    if route == "POST /me/presence":
        home = bool(body.get("home"))
        try:
            house.update_item(Key={"houseId": house_id, "sk": f"member#{me}"}, UpdateExpression="SET home = :h",
                              ConditionExpression="attribute_exists(sk)", ExpressionAttributeValues={":h": home})
        except house.meta.client.exceptions.ConditionalCheckFailedException:
            return reply(404, {"message": "You are not a member of this house"})
        return reply(200, {"home": home})
    return reply(404, {"message": "Unknown route"})
