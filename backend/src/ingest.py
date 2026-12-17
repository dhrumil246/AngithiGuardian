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
                    split_device_id, state_from_ppm, metric, push, telegram)

sfn = boto3.client("stepfunctions")
TREND_LEN = 30           # per-minute points kept on the room for the dashboard curve
ACT_NO_RESPONSE_S = 120  # act with nobody pressing "I'm awake" for this long also escalates
COOLDOWN_S = 5 * 60      # a new call chain no sooner than this after the last one: a flapping device can't spam calls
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
        room = house.get_item(Key=key).get("Item")
        if not room:
            return {"ignored": "unknown room"}
        if room.get("state") != "fault":  # a faulty device is not protecting the room: tell the family once
            log_event(house_id, room_id, "state", f"{room.get('state', 'safe')} to fault: CO sensor not responding")
            text = (f"{room.get('name', room_id)}: the CO sensor stopped responding. "
                    "The device is not protecting the room right now. Check its wiring.")
            telegram(text, house_id)
            push(house_id, "Device fault", text, f"/#/room/{room_id}/health")
        house.update_item(Key=key,
                          UpdateExpression="SET #s = :s, note = :n, lastSeen = :t, health = :h",
                          ExpressionAttributeNames={"#s": "state"},
                          ExpressionAttributeValues={":s": "fault", ":n": STATUS_NOTE["fault"], ":t": ts,
                                                     ":h": event.get("health", [])})
        return {"state": "fault"}

    key = {"houseId": house_id, "sk": f"room#{room_id}"}
    room = house.get_item(Key=key).get("Item")
    if not room:  # a device with no room in the house writes nothing
        return {"ignored": "unknown room"}
    readings.put_item(Item={"deviceId": device_id, "ts": ts, "ppm": _dec(ppm), "ttl": int(time.time()) + 7 * 86400})
    if not status:  # warming and self-test readings would draw false dips on the CO graph
        metric("CO", ppm, {"House": house_id, "Room": room_id})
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
    # Calm only on a trusted low reading: a rebooting device sends 0 with status "warming".
    calm = state_from_ppm(ppm) == "safe" and not status
    ack_at = int(room.get("ackAt", 0))

    act_since = int(room.get("actSince", 0))
    if state in ("act", "danger") and not act_since:
        act_since = ts
    if calm:
        act_since = 0

    updates = {
        "state": state, "ppm": _dec(ppm), "lastSeen": ts, "trend": [_dec(x) for x in trend], "trendAt": trend_at,
        "minsToDanger": minutes_to_danger(trend), "door": event.get("door", "closed"),
        "angithi": event.get("angithi", "off"), "vent": event.get("vent", "closed"), "fan": bool(event.get("fan")),
        "heater": bool(event.get("heater")), "battery": event.get("battery"), "rssi": event.get("rssi"),
        "fw": event.get("fw"), "acted": acted, "actSince": act_since, "offlineAlerted": False,
    }
    # ackAt is written only when it changes here, so an "I'm going" or "press 1" that lands meanwhile is never lost.
    if calm and (ack_at or room.get("awakeAt")):
        updates["ackAt"], updates["awakeAt"], ack_at = 0, 0, 0
    elif event.get("awake") and not room.get("awakeAt") and not calm:
        updates["awakeAt"] = ts
        if not ack_at:
            updates["ackAt"], updates["ackBy"], ack_at = ts, "device", ts
        log_event(house_id, room_id, "ack", "Pressed “I’m awake” on the device")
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

    # Start calling before anything else that talks to the outside world can fail.
    no_response = state == "act" and not ack_at and act_since and ts - act_since >= ACT_NO_RESPONSE_S * 1000
    cooled = ts - int(room.get("lastEscalationAt", 0)) >= COOLDOWN_S * 1000
    if (state == "danger" or no_response) and not room.get("escalation") and cooled:
        try:
            run = sfn.start_execution(
                stateMachineArn=os.environ["ESCALATION_ARN"],
                name=f"{house_id}-{room_id}-{act_since or ts}",  # one chain per episode, even if two readings race
                input=json.dumps({"houseId": house_id, "roomId": room_id, "index": 0, "round": 0, "startedAt": ts}),
            )
            updates["escalation"], updates["lastEscalationAt"] = run["executionArn"], ts
            metric("CallChainsStarted", 1)
            log_event(house_id, room_id, "escalation", "Started calling family")
        except sfn.exceptions.ExecutionAlreadyExists:
            pass  # the racing reading already started it

    if state != prev_state:
        log_event(house_id, room_id, "state", f"{prev_state} to {state} at {ppm:.0f} ppm")
        name = room.get("name", room_id)
        if state == "danger":
            push(house_id, f"Danger: gas in {name}", f"CO {ppm:.0f} ppm. Calling family now.", f"/#/alert/{room_id}")
        elif state == "act" and prev_state != "danger":
            push(house_id, f"Gas rising in {name}", f"CO {ppm:.0f} ppm. The device opened the window and woke the room.",
                 f"/#/room/{room_id}")

    expr = "SET " + ", ".join(f"#{k} = :{k}" for k in updates)
    house.update_item(
        Key=key,
        UpdateExpression=expr,
        ExpressionAttributeNames={f"#{k}": k for k in updates},
        ExpressionAttributeValues={f":{k}": v for k, v in updates.items()},
    )
    return {"state": state}
