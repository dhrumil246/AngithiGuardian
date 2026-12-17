"""Scheduled jobs (EventBridge Scheduler, Asia/Kolkata):
  offline   every 5 min  flag rooms whose device went silent; a silent alarm is never shown as safe
  selftest  9:00 PM      ask every device to run its self-test
  morning   7:00 AM      one-line report per house of last night's peak CO
  weather   6:00 PM      tonight's risk from the forecast (Open-Meteo): cold, still nights are the dangerous ones
"""
import json
import time
import urllib.request

from boto3.dynamodb.conditions import Key

from common import OFFLINE_AFTER_S, house, log_event, night_risk, now_ms, push, readings, telegram
from escalate import iot_data, room_title


def all_items():
    # ponytail: full scan, fine for a few houses; add a GSI on sk if this grows past a few hundred rooms
    items, kwargs = [], {}
    while True:
        page = house.scan(**kwargs)
        items += page["Items"]
        if "LastEvaluatedKey" not in page:
            return items
        kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def all_rooms():
    return [i for i in all_items() if i["sk"].startswith("room#")]


def offline(_event):
    now = now_ms()
    for r in all_rooms():
        silent = now - int(r.get("lastSeen", 0)) > OFFLINE_AFTER_S * 1000
        if silent and r.get("lastSeen") and not r.get("offlineAlerted"):
            where = room_title(r.get("name", r["sk"][5:]))
            log_event(r["houseId"], r["sk"][5:], "offline", "Device stopped sending readings")
            in_alarm = r.get("state") in ("act", "danger")
            text = (f"{where}: the device went silent during an alarm. Go to the room now." if in_alarm else
                    f"{where}: device offline for 10+ min. Check its power and Wi-Fi. It is not protecting the room right now.")
            telegram(text, r["houseId"])
            push(r["houseId"], "Device offline", text, f"/#/room/{r['sk'][5:]}")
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
    for house_id, lines in by_house.items():
        telegram("सुप्रभात। रात की रिपोर्ट / Last night:\n" + "\n".join(lines), house_id)


def weather(_event):
    for meta in (i for i in all_items() if i["sk"] == "meta" and "lat" in i and "lon" in i):
        url = (f"https://api.open-meteo.com/v1/forecast?latitude={float(meta['lat'])}&longitude={float(meta['lon'])}"
               "&hourly=temperature_2m,wind_speed_10m&forecast_days=2&timezone=Asia%2FKolkata")
        try:
            with urllib.request.urlopen(url, timeout=10) as r:
                hourly = json.load(r)["hourly"]
        except (OSError, ValueError, KeyError) as e:
            print(json.dumps({"weather_error": str(e), "house": meta["houseId"]}))
            continue
        night = slice(22, 31)  # hours from 10 PM today to 6 AM tomorrow (the series starts at midnight today)
        temps, winds = hourly["temperature_2m"][night], hourly["wind_speed_10m"][night]
        risk, low = night_risk(temps, winds), round(min(temps))
        house.update_item(Key={"houseId": meta["houseId"], "sk": "meta"},
                          UpdateExpression="SET tonightRisk = :r, outsideC = :c",
                          ExpressionAttributeValues={":r": risk, ":c": low})
        if risk == "high":
            text = (f"Tonight goes down to {low}°C with little wind. Keep the angithi out of the bedroom, "
                    "or leave a window open a little. / आज रात बहुत ठंड है: अंगीठी कमरे से बाहर रखें या खिड़की थोड़ी खुली रखें।")
            push(meta["houseId"], "Cold, still night ahead", text, "/")
            telegram(text, meta["houseId"])


def handler(event, _context):
    jobs = {"offline": offline, "selftest": selftest, "morning": morning, "weather": weather}
    return jobs[event["job"]](event)

