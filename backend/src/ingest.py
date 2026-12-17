"""IoT rule target: one telemetry message from a room device.

Topic: ag/<houseId>-<roomId>/telemetry, every 5 s. Payload:
  {"ppm": 41.5, "door": "closed", "angithi": "lit", "vent": "closed", "fan": false, "heater": true,
   "battery": 92, "rssi": -58, "awake": false, "fw": "1.3", "smoke": 3,
   "status": "warming" | "fault" | "test" (optional), "health": [{part, ok, status, detail}], "tested": true (after a self-test)}
The device already acted on its own (offline rule); this records it, predicts, and starts escalation.
"""
import json
import os
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import boto3

from common import (ACT_PPM, house, log_event, minutes_to_danger, now_ms, readings, room_state,
                    split_device_id, state_from_ppm, push, telegram)

sfn = boto3.client("stepfunctions")
TREND_LEN = 30           # per-minute points kept on the room for the dashboard curve
ACT_NO_RESPONSE_S = 120  # act with nobody pressing "I'm awake" for this long also escalates
IST = timezone(timedelta(hours=5, minutes=30))
STATUS_NOTE = {"warming": "Sensor warming up", "fault": "CO sensor not responding", "test": "Self-test running"}


def _dec(v):
    return Decimal(str(v))


def handler(event, _context):
    device_id = event["deviceId"]
    house_id, room_id = split_device_id(device_id)
    ppm = float(event["ppm"])
    ts = now_ms()
    status = event.get("status")
    if status == "fault" and state_from_ppm(ppm) in ("safe", "watch"):  # no trustworthy reading
        key = {"houseId": house_id, "sk": f"room#{room_id}"}
        room = house.get_item(Key=key).get("Item") or {}
        if room.get("state") != "fault":  # a faulty device is not protecting the room: tell the family once
            log_event(house_id, room_id, "state", f"{room.get('state', 'safe')} to fault: CO sensor not responding")
            text = (f"{room.get('name', room_id)}: the CO sensor stopped responding. "
                    "The device is not protecting the room right now. Check its wiring.")
            telegram(text)
            push(house_id, "Device fault", text, f"/#/room/{room_id}/health")
        house.update_item(Key=key,
                          UpdateExpression="SET #s = :s, note = :n, lastSeen = :t, health = :h",
                          ExpressionAttributeNames={"#s": "state"},
                          ExpressionAttributeValues={":s": "fault", ":n": STATUS_NOTE["fault"], ":t": ts,
                                                     ":h": event.get("health", [])})
        return {"state": "fault"}

    readings.put_item(Item={"deviceId": device_id, "ts": ts, "ppm": _dec(ppm), "ttl": int(time.time()) + 7 * 86400})

    key = {"houseId": house_id, "sk": f"room#{room_id}"}
    room = house.get_item(Key=key).get("Item") or {}
    prev_state = room.get("state", "safe")
    state = room_state(ppm, status)

    trend = [float(x) for x in room.get("trend", [])]
    if ts - int(room.get("trendAt", 0)) >= 60_000:
        trend = (trend + [ppm])[-TREND_LEN:]
        trend_at = ts
    else:
        trend[-1:] = [ppm]  # refresh the current minute
        trend_at = int(room.get("trendAt", ts))

    acted = event.get("vent") == "open" or ppm >= ACT_PPM
    ack_at = int(room.get("ackAt", 0))
    if event.get("awake") and not ack_at:
        ack_at = ts
        log_event(house_id, room_id, "ack", "Pressed “I’m awake” on the device")

    act_since = int(room.get("actSince", 0))
    if state in ("act", "danger") and not act_since:
        act_since = ts
    calm = state_from_ppm(ppm) == "safe"  # warming and test with a low reading also end an alarm
    if calm:
        act_since, ack_at = 0, 0

    updates = {
        "state": state, "ppm": _dec(ppm), "lastSeen": ts, "trend": [_dec(x) for x in trend], "trendAt": trend_at,
        "minsToDanger": minutes_to_danger(trend), "door": event.get("door", "closed"),
        "angithi": event.get("angithi", "off"), "vent": event.get("vent", "closed"), "fan": bool(event.get("fan")),
        "heater": bool(event.get("heater")), "battery": event.get("battery"), "rssi": event.get("rssi"),
        "fw": event.get("fw"), "acted": acted, "actSince": act_since, "ackAt": ack_at, "offlineAlerted": False,
    }
    if "smoke" in event:
        updates["smoke"] = event["smoke"]
    if "health" in event:
        updates["health"] = event["health"]
    if event.get("tested"):
        all_ok = all(h.get("ok") for h in event.get("health", []))
        when = datetime.fromtimestamp(ts / 1000, IST).strftime("%-d %b, %-I:%M %p")
        updates["lastSelfTest"] = f"{when} {'✓' if all_ok else '✗'}"
        log_event(house_id, room_id, "selftest", "Self-test passed" if all_ok else "Self-test found a problem")
    updates["note"] = STATUS_NOTE.get(state, "")
    if calm:
        updates["escalation"] = ""
        updates["alerted"] = []

    if state != prev_state:
        log_event(house_id, room_id, "state", f"{prev_state} to {state} at {ppm:.0f} ppm")
        name = room.get("name", room_id)
        if state == "danger":
            push(house_id, f"Danger: gas in {name}", f"CO {ppm:.0f} ppm. Calling family now.", f"/#/alert/{room_id}")
        elif state == "act" and prev_state != "danger":
            push(house_id, f"Gas rising in {name}", f"CO {ppm:.0f} ppm. The device opened the window and woke the room.",
                 f"/#/room/{room_id}")

    no_response = state == "act" and not ack_at and act_since and ts - act_since >= ACT_NO_RESPONSE_S * 1000
    if (state == "danger" or no_response) and not room.get("escalation"):
        run = sfn.start_execution(
            stateMachineArn=os.environ["ESCALATION_ARN"],
            input=json.dumps({"houseId": house_id, "roomId": room_id, "index": 0, "startedAt": ts}),
        )
        updates["escalation"] = run["executionArn"]
        log_event(house_id, room_id, "escalation", "Started calling family")

    expr = "SET " + ", ".join(f"#{k} = :{k}" for k in updates)
    house.update_item(
        Key=key,
        UpdateExpression=expr,
        ExpressionAttributeNames={f"#{k}": k for k in updates},
        ExpressionAttributeValues={f":{k}": v for k, v in updates.items()},
    )
    return {"state": state}
