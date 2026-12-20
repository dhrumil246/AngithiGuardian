"""Fixed simulation only. Neither caller controls the topic or readings.

During the night's Call stage a family chain rings each contact in turn until someone presses 1.
CALLS=off keeps the fixed 14 s Call stage, fake rings nobody (each contact times out), and twilio
places real calls. Phone numbers and Twilio keys live only in a private SSM parameter.
"""
import base64
import hashlib
import hmac
import json
import os
import time
from datetime import datetime, timezone
from urllib.parse import parse_qsl, urlencode
from urllib.request import Request, urlopen
from xml.sax.saxutils import escape

import boto3
from boto3.dynamodb.conditions import Key

TOPIC = "angithi/guardian/device-001/telemetry"
ALERT_TOPIC = "angithi/guardian/device-001/alert"  # short text for the device OLED
BASE = [1834, 1836, 1833, 1835, 1834]
RISE = [1880, 1940, 2030, 2130, 2250]
SCENARIOS = {
    "baseline": [(x, "Baseline") for x in BASE],
    "rising": [(x, "Baseline") for x in BASE] + [(x, "Watch") for x in RISE],
    "critical": [(x, "Baseline") for x in BASE] + [(x, "Watch") for x in RISE]
                + [(x, "Act") for x in [2360, 2450, 2540, 2600]]
                + [(x, "Call") for x in [2700, 2750, 2800, 2820]],
}


SCENARIOS["night"] = (
    SCENARIOS["critical"][:10] + [(2300 + i * 40, "Act") for i in range(9)]
    + [(2680 + i * 10, "Call") for i in range(14)]
    + [(2780 - i * 90, "Recovery") for i in range(11)]
    + SCENARIOS["baseline"]
)

NAMES = ["Rahul", "Meera", "Neighbour"]  # fake mode; twilio mode takes names from the parameter
RING = 12          # fake mode: seconds before a contact counts as missed
WATCHDOG = 150     # twilio mode: no final callback after this long counts as failed
HOLD = 240         # longest Call stage while the chain runs
DAILY_CALLS = 15
LOCK = {"deviceId": "replay-lock", "timestamp": "night"}
ARM = {"deviceId": "armed", "timestamp": "sensor"}
ARM_SECONDS = 600
# Armed sensor demo: rise in raw ADC counts above the baseline captured at arming. Tuned on the bench MQ-2
# with a hand-sanitizer swab (19 Dec: baseline ~145, noise ~15, swab +200 to +550 for ~90 s). A relative
# change in an uncalibrated signal, never a gas concentration.
WATCH_RISE, ACT_RISE = 100, 200
# A loose ground read 2830 then 0, with 1 s jumps over 1000 counts. Such samples never escalate.
FAULT_HIGH, FAULT_LOW, FAULT_STEP, SETTLE = 2500, 40, 800, 30
ACT_HOLD, CLEAR_HOLD = 10, 10   # seconds in Act before Call (the I'm awake window), quiet seconds before re-arming
FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def notify(title, detail="", blink=False):
    """Best effort: a failed publish never affects the run. Compact JSON, as the firmware's parser expects."""
    try:
        payload = json.dumps({"title": title, "detail": detail, "blink": blink}, separators=(",", ":"))
        boto3.client("iot-data").publish(topic=ALERT_TOPIC, qos=0, payload=payload.encode())
    except Exception as exc:
        print(json.dumps({"notify_error": type(exc).__name__}))


def reading(raw, stage, when):
    return dict(deviceId="device-001", timestamp=when.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                sensor="xcluma-mq7", rawAdc=raw, adcResolution=12, analogPin=34,
                readingType="raw_adc", mode="simulated", demoStage=stage)


def hardware_active(table):
    rows = table.query(KeyConditionExpression=Key("deviceId").eq("device-001"),
                       Limit=20, ScanIndexForward=False, ConsistentRead=True)["Items"]
    return any(r["mode"] == "hardware" and time.time() - datetime.fromisoformat(r["receivedAt"]).timestamp() < 30
               for r in rows)


def start(event, context):
    table = boto3.resource("dynamodb").Table(os.environ["TABLE"])
    if hardware_active(table):
        return {"statusCode":409, "body":"Hardware active. Replay disabled."}
    now = int(time.time())
    try:
        table.put_item(Item={**LOCK, "expires":now+300},
                       ConditionExpression="attribute_not_exists(deviceId) OR #ttl < :now",
                       ExpressionAttributeNames={"#ttl":"expires"},
                       ExpressionAttributeValues={":now":now})
    except table.meta.client.exceptions.ConditionalCheckFailedException:
        return {"statusCode":409, "body":"Replay in progress. Wait for it to finish."}
    # The API's own address, for Twilio webhooks. An env reference to the API would be circular.
    api = "https://" + event.get("requestContext", {}).get("domainName", "")
    boto3.client("lambda").invoke(FunctionName=os.environ["WORKER"], InvocationType="Event",
                                  Payload=json.dumps({"start":now, "api":api}).encode())
    return {"statusCode":202, "body":"Starting simulated night"}


def run(event, context):
    if time.time() - event["start"] > 10:
        return
    os.environ["API_URL"] = event.get("api", "")
    table = boto3.resource("dynamodb").Table(os.environ["TABLE"])
    iot = boto3.client("iot-data")

    def publish(raw, stage):
        msg = reading(raw, stage, datetime.now(timezone.utc))
        iot.publish(topic=TOPIC, qos=1, payload=json.dumps(msg).encode())
        return msg["timestamp"]
    try:
        night(table, publish)
    finally:
        table.delete_item(Key=LOCK)


def night(table, publish, sleep=time.sleep, clock=time.time):
    first = {}
    chained = False
    for raw, stage in SCENARIOS["night"]:
        if stage == "Call" and chained:
            continue  # the chain replaced the fixed Call samples
        if hardware_active(table):
            return
        stamp = publish(raw, stage)
        first.setdefault(stage, stamp)
        if stage == "Call" and os.environ.get("CALLS", "off") != "off":
            chained = ring(table, publish, stamp, first["Act"], sleep, clock)
        sleep(1)


# Family chain. State lives on the first Call row: callState, callIndex, contacts, calls[].

def iso(now):
    return datetime.fromtimestamp(now, timezone.utc).strftime(FORMAT)


def key(stamp):
    return {"deviceId": "device-001", "timestamp": stamp}


def row(table, stamp):
    return table.get_item(Key=key(stamp), ConsistentRead=True).get("Item", {})


def step(name, now):
    return {"name": name, "status": "ringing", "at": iso(now)}


_voice = None


def config():
    global _voice
    if _voice is None:
        value = boto3.client("ssm").get_parameter(Name=os.environ["VOICE_PARAM"], WithDecryption=True)
        _voice = json.loads(value["Parameter"]["Value"])
    return _voice


def contacts():
    return [c["name"] for c in config()["contacts"]] if os.environ.get("CALLS") == "twilio" else NAMES


def save(table, incident, index, **fields):
    """index None starts the chain. Otherwise contact `index` must still be the one ringing."""
    values = {f":{k}": v for k, v in fields.items()}
    if index is None:
        condition = "attribute_exists(deviceId) AND attribute_not_exists(callState)"
    else:
        condition = "callIndex = :index AND callState = :calling"
        values.update({":index": index, ":calling": "calling"})
    try:
        table.update_item(Key=key(incident), UpdateExpression="SET " + ", ".join(f"#{k} = :{k}" for k in fields),
                          ConditionExpression=condition, ExpressionAttributeNames={f"#{k}": k for k in fields},
                          ExpressionAttributeValues=values)
        return True
    except table.meta.client.exceptions.ConditionalCheckFailedException:
        return False


def ring(table, publish, incident, act, sleep, clock):
    """Hold the Call stage while the chain runs. False means the occupant answered and nobody is called."""
    for _ in range(10):  # the IoT rule stores the first Call row asynchronously
        if row(table, incident):
            break
        sleep(0.5)
    else:
        return False
    names = contacts()
    if row(table, act).get("awakeAt"):
        save(table, incident, None, callState="skipped", contacts=names, calls=[])
        return False
    begin(table, incident, clock())
    raw, end = 2680, clock() + HOLD
    while True:
        sleep(2)
        if hardware_active(table):
            return True
        state = tick(table, incident, clock())
        if state.get("callState") != "calling":
            break
        if clock() > end:
            save(table, incident, state["callIndex"], callState="ended")
            break
        raw = min(2900, raw + 8)
        publish(raw, "Call")
    for _ in range(3):  # let both screens show the outcome before Recovery
        sleep(1)
        publish(raw, "Call")
    return True


def begin(table, incident, now):
    names = contacts()
    if save(table, incident, None, callMode=os.environ["CALLS"], callState="calling", callIndex=0,
            contacts=names, calls=[step(names[0], now)], ringAt=int(now)):
        notify("CALLING", f"{names[0]} (1 of {len(names)})", True)
        dial(table, incident, 0, now)


def tick(table, incident, now):
    state = row(table, incident)
    if state.get("callState") == "calling":
        fake = state["callMode"] == "fake"
        if now - int(state["ringAt"]) >= (RING if fake else WATCHDOG):
            outcome(table, incident, state["callIndex"], "no-answer" if fake else "failed", now)
            state = row(table, incident)
    return state


def outcome(table, incident, index, status, now):
    """Contact `index` finished without pressing 1. Ring the next one or end the chain."""
    state = row(table, incident)
    if state.get("callState") != "calling" or index is None or state.get("callIndex") != index:
        return
    index = int(index)
    calls, names = state["calls"], state["contacts"]
    calls[index].update(status=status, at=iso(now))
    if index + 1 == len(names):
        if save(table, incident, index, calls=calls, callState="exhausted"):
            notify("NO ANSWER", "Next: 112 (not dialled)", True)
    elif save(table, incident, index, calls=calls + [step(names[index + 1], now)],
              callIndex=index + 1, ringAt=int(now)):
        notify("CALLING", f"{names[index + 1]} ({index + 2} of {len(names)})", True)
        dial(table, incident, index + 1, now)


def confirm(table, incident, index, via, now):
    state = row(table, incident)
    if state.get("callState") != "calling" or index is None or state.get("callIndex") != index:
        return None
    index = int(index)
    calls = state["calls"]
    calls[index].update(status="answered", at=iso(now))
    name = calls[index]["name"]
    if save(table, incident, index, calls=calls, callState="acknowledged", ackBy=name, ackVia=via,
            acknowledgedAt=iso(now)):
        notify(name.upper()[:10], "is coming: pressed 1" if via == "phone" else "is coming: answered")
        return name


def dial(table, incident, index, now):
    if os.environ.get("CALLS") != "twilio":
        return
    try:
        day = iso(now)[:10]
        table.update_item(Key={"deviceId": "call-budget", "timestamp": day},
                          UpdateExpression="ADD #n :one SET #ttl = :expires",
                          ConditionExpression="attribute_not_exists(#n) OR #n < :limit",
                          ExpressionAttributeNames={"#n": "calls", "#ttl": "expires"},
                          ExpressionAttributeValues={":one": 1, ":limit": DAILY_CALLS, ":expires": int(now) + 172800})
        person, voice = config()["contacts"][index], config()
        base, query = os.environ["API_URL"] + "/voice/", "?" + urlencode({"t": incident, "i": index})
        twilio(voice, "Calls.json", To=person["phone"], From=voice["from"], Timeout=25, TimeLimit=90,
               Twiml=twiml(person["name"], base + "gather" + query), StatusCallback=base + "status" + query)
    except Exception as exc:  # daily limit, Twilio refusal or network: move on rather than stall
        print(json.dumps({"call_error": type(exc).__name__, "index": index}))
        outcome(table, incident, index, "failed", now)


def twilio(voice, path, **fields):
    auth = base64.b64encode(f"{voice['sid']}:{voice['token']}".encode()).decode()
    request = Request(f"https://api.twilio.com/2010-04-01/Accounts/{voice['sid']}/{path}",
                      data=urlencode(fields).encode(), headers={"Authorization": "Basic " + auth})
    with urlopen(request, timeout=8) as response:
        return json.loads(response.read())


def say(text, language="hi-IN"):
    return f'<Say voice="Polly.Aditi" language="{language}">{escape(text)}</Say>'


def twiml(name, action):
    hindi = (f"यह एक अभ्यास है, असली आपातकाल नहीं। अंगीठी गार्डियन से {name} जी के लिए संदेश। "
             "कमरे में गैस बढ़ रही है और कोई जवाब नहीं दे रहा। अगर आप जा रहे हैं, तो 1 दबाइए।")
    english = "This is a drill from Angithi Guardian. Gas is rising in the room and nobody is answering. Press 1 if you are going."
    return (f'<Response><Gather numDigits="1" timeout="6" action="{escape(action)}">'
            + say(hindi) + say(english, "en-IN") + say(hindi)
            + "</Gather>" + say("No key pressed. Goodbye.", "en-IN") + "</Response>")


def signed(url, params, signature, token):
    data = url + "".join(k + params[k] for k in sorted(params))
    expected = base64.b64encode(hmac.new(token.encode(), data.encode(), hashlib.sha1).digest()).decode()
    return hmac.compare_digest(expected, signature)


def callback(event):
    """Twilio webhooks. Only signed requests for this account are accepted."""
    body = event.get("body") or ""
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode()
    params, query = dict(parse_qsl(body, keep_blank_values=True)), event.get("rawQueryString", "")
    url = f"https://{event['requestContext']['domainName']}{event['rawPath']}?{query}"
    if os.environ.get("CALLS") != "twilio":
        return {"statusCode": 403}
    voice = config()
    if params.get("AccountSid") != voice["sid"] or not signed(url, params, event["headers"].get("x-twilio-signature", ""), voice["token"]):
        return {"statusCode": 403}
    fields = dict(parse_qsl(query))
    os.environ["API_URL"] = f"https://{event['requestContext']['domainName']}"  # for dialling the next contact
    table, now = boto3.resource("dynamodb").Table(os.environ["TABLE"]), time.time()
    incident, index = fields.get("t", ""), int(fields.get("i", -1))
    if event["rawPath"].endswith("/gather"):
        name = params.get("Digits") == "1" and confirm(table, incident, index, "phone", now)
        text = "धन्यवाद। परिवार को बता दिया गया है।" if name else "कोई पुष्टि नहीं हुई। अलविदा।"
        return {"statusCode": 200, "headers": {"Content-Type": "text/xml"}, "body": f"<Response>{say(text)}</Response>"}
    status = params.get("CallStatus", "failed")
    outcome(table, incident, index, "no-key" if status == "completed" else status, now)
    return {"statusCode": 204}


def answer(event):
    """Dashboard fallback: the contact now ringing answers in the app."""
    incident = event.get("body") or ""
    if not incident:
        return {"statusCode": 409, "body": "No matching call"}
    table = boto3.resource("dynamodb").Table(os.environ["TABLE"])
    state = row(table, incident)
    if state.get("callState") == "acknowledged" or confirm(table, incident, state.get("callIndex"), "app", time.time()):
        return {"statusCode": 200, "body": "Answered in the app"}
    return {"statusCode": 409, "body": "No call is ringing"}


def armed(table, now):
    item = table.get_item(Key=ARM, ConsistentRead=True).get("Item")
    return item if item and int(item["expires"]) > now else None


def sensor_stage(table, data, prior, now):
    """Stage for a hardware sample. Monitoring unless the owner armed the demo in the last 10 minutes."""
    arm = armed(table, now)
    if not arm:
        return "Monitoring", {}
    def seconds(start):
        return (datetime.strptime(data["timestamp"], FORMAT) - datetime.strptime(start, FORMAT)).total_seconds()
    raw = data["rawAdc"]
    rise = raw - int(arm["baseline"])
    level = 2 if rise >= ACT_RISE else 1 if rise >= WATCH_RISE else 0
    stage = prior["status"] if prior and prior["status"] != "Monitoring" else "Armed"
    since = prior.get("stageSince", data["timestamp"]) if prior and stage == prior["status"] else data["timestamp"]
    held = seconds(since)
    extra = {"baseline": int(arm["baseline"]), "armedUntil": iso(int(arm["expires"]))}
    if raw >= FAULT_HIGH or raw <= FAULT_LOW or (prior and abs(raw - int(prior["rawAdc"])) >= FAULT_STEP):
        extra["faultAt"] = data["timestamp"]
    elif prior and prior.get("faultAt") and seconds(prior["faultAt"]) < SETTLE:
        extra["faultAt"] = prior["faultAt"]
    if "faultAt" in extra:  # wiring fault or settling after one: drop any Watch or Act, keep calls already ringing
        new = "Call" if stage == "Call" else "Armed"
        return new, dict(extra, stageSince=since if new == stage else data["timestamp"])
    if stage == "Armed":
        new = "Watch" if level else "Armed"
    elif stage == "Watch":
        new = ("Armed", "Watch", "Act")[level]
    elif stage == "Act":
        awake = row(table, since).get("awakeAt")
        new = "Recovery" if not level else "Call" if held >= ACT_HOLD and not awake else "Act"
    elif stage == "Call":
        new = "Call" if level or row(table, since).get("callState") == "calling" else "Recovery"
    else:  # Recovery
        new = "Watch" if level else "Armed" if held >= CLEAR_HOLD else "Recovery"
    return new, dict(extra, stageSince=since if new == stage else data["timestamp"])


SCREEN = {"Armed": ("ARMED", "Watching the sensor"), "Watch": ("WATCH", "Signal rising"),
          "Act": ("WAKE UP!", "Press I'm awake", True), "Recovery": ("RECOVERY", "Signal falling"),
          "Monitoring": ("",)}


def announce(prior, status, extra):
    """OLED text for an armed hardware stage change. Call is announced by the chain itself."""
    if extra.get("faultAt") and not (prior or {}).get("faultAt"):  # first sample of a new fault
        notify("CHECK WIRE", "Signal jumped: paused", True)
    else:
        before = (prior or {}).get("status") or "Monitoring"
        if status != before and status in SCREEN and (before, status) != ("Monitoring", "Armed"):  # arm() says ARMED
            notify(*SCREEN[status])


def arm(event):
    """Arm (or with body off, disarm) the real-sensor demo for 10 minutes, with a baseline from live readings."""
    table, now = boto3.resource("dynamodb").Table(os.environ["TABLE"]), time.time()
    if (event.get("body") or "") == "off":
        table.delete_item(Key=ARM)
        notify("")  # clears the OLED alert
        return {"statusCode": 200, "body": "Disarmed"}
    rows = [r for r in table.query(KeyConditionExpression=Key("deviceId").eq("device-001"), Limit=20,
                                   ScanIndexForward=False, ConsistentRead=True)["Items"]
            if r["mode"] == "hardware" and now - datetime.fromisoformat(r["receivedAt"]).timestamp() < 30]
    if len(rows) < 5:
        return {"statusCode": 409, "body": "No live sensor readings. Connect the ESP32 first."}
    if rows[0]["status"] not in ("Monitoring", "Armed"):
        return {"statusCode": 409, "body": "A sensor incident is in progress."}
    values = sorted(int(r["rawAdc"]) for r in rows[:10])
    baseline, expires = values[len(values) // 2], int(now) + ARM_SECONDS
    table.put_item(Item={**ARM, "baseline": baseline, "expires": expires})
    notify("ARMED", f"Baseline {baseline}")
    return {"statusCode": 200, "body": json.dumps({"baseline": baseline, "until": iso(expires)})}


def route(event, context):
    """One function for the replay trigger and the call chain. API Gateway applies auth per route."""
    action = {"POST /replay": start, "POST /arm": lambda e, c: arm(e), "POST /voice/answer": lambda e, c: answer(e),
              "POST /voice/status": lambda e, c: callback(e), "POST /voice/gather": lambda e, c: callback(e)}
    return action.get(event.get("routeKey"), lambda e, c: {"statusCode": 404})(event, context)
