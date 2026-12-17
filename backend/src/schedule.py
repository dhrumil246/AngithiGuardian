"""Scheduled jobs (EventBridge Scheduler, Asia/Kolkata):
  offline   every 5 min  flag rooms whose device went silent; a silent alarm is never shown as safe
  selftest  9:00 PM      ask every device to run its self-test
  morning   7:00 AM      one-line report per house of last night's peak CO
"""
import json
import time

from boto3.dynamodb.conditions import Key

from common import OFFLINE_AFTER_S, house, log_event, now_ms, readings, telegram
from escalate import iot_data, room_title


def all_rooms():
    # ponytail: full scan, fine for a few houses; add a GSI on sk if this grows past a few hundred rooms
    items, kwargs = [], {}
    while True:
        page = house.scan(**kwargs)
        items += page["Items"]
        if "LastEvaluatedKey" not in page:
            return [i for i in items if i["sk"].startswith("room#")]
        kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def offline(_event):
    now = now_ms()
    for r in all_rooms():
        silent = now - int(r.get("lastSeen", 0)) > OFFLINE_AFTER_S * 1000
        if silent and r.get("lastSeen") and not r.get("offlineAlerted"):
            where = room_title(r.get("name", r["sk"][5:]))
            log_event(r["houseId"], r["sk"][5:], "offline", "Device stopped sending readings")
            telegram(f"{where}: device offline for 10+ min. Check its power and Wi-Fi. It is not protecting the room right now.")
            house.update_item(Key={"houseId": r["houseId"], "sk": r["sk"]},
                              UpdateExpression="SET offlineAlerted = :t", ExpressionAttributeValues={":t": True})


def selftest(_event):
    for r in all_rooms():
        iot_data().update_thing_shadow(thingName=f"{r['houseId']}-{r['sk'][5:]}",
                                       payload=json.dumps({"state": {"desired": {"selftest": now_ms()}}}).encode())


def morning(_event):
    since = int((time.time() - 12 * 3600) * 1000)
    by_house: dict[str, list[str]] = {}
    for r in all_rooms():
        device = f"{r['houseId']}-{r['sk'][5:]}"
        rows = readings.query(KeyConditionExpression=Key("deviceId").eq(device) & Key("ts").gte(since))["Items"]
        peak = max((float(x["ppm"]) for x in rows), default=None)
        where = room_title(r.get("name", r["sk"][5:]))
        line = f"{where}: no readings last night" if peak is None else f"{where}: highest CO {peak:.0f} ppm"
        by_house.setdefault(r["houseId"], []).append(line)
    for lines in by_house.values():
        telegram("सुप्रभात। रात की रिपोर्ट / Last night:\n" + "\n".join(lines))


def handler(event, _context):
    return {"offline": offline, "selftest": selftest, "morning": morning}[event["job"]](event)

