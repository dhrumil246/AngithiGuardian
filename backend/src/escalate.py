"""Step Functions tasks for one danger episode: call the next person, then check for an acknowledgement.

Order: other rooms at home hear their own device speak (first call only), then members who are away
in call order, then the neighbour. Calls go through Amazon Connect when configured, else Telegram.
"""
import json
import os

import boto3
from botocore.exceptions import ClientError
from boto3.dynamodb.conditions import Key

from common import house, log_event, metric, now_ms, push, telegram

ROUNDS = 3  # go through the call list up to this many times while the room stays in danger

connect = boto3.client("connect")
iot = boto3.client("iot")
_iot_data = None


def iot_data():
    global _iot_data
    if _iot_data is None:
        endpoint = iot.describe_endpoint(endpointType="iot:Data-ATS")["endpointAddress"]
        _iot_data = boto3.client("iot-data", endpoint_url=f"https://{endpoint}")
    return _iot_data


def room_title(name: str) -> str:
    return name if any(w in name.lower() for w in ("room", "kitchen")) else f"{name}’s room"


def load(house_id: str):
    items = house.query(KeyConditionExpression=Key("houseId").eq(house_id))["Items"]
    meta = next((i for i in items if i["sk"] == "meta"), {})
    rooms = {i["sk"][5:]: i for i in items if i["sk"].startswith("room#")}
    members = sorted((i for i in items if i["sk"].startswith("member#")), key=lambda m: int(m.get("order", 99)))
    return meta, rooms, members


def contacts(meta, members):
    """Who gets a phone call, in order: members away from home, then the neighbour."""
    people = [{"name": m["sk"][7:], "phone": m.get("phone", "")} for m in members if not m.get("home")]
    if meta.get("neighbourPhone"):
        people.append({"name": meta.get("neighbourName", "Neighbour"), "phone": meta["neighbourPhone"]})
    return people


def place_call(phone: str, message: str, who: dict) -> str:
    instance, flow, source = (os.environ.get(k) for k in ("CONNECT_INSTANCE_ID", "CONNECT_FLOW_ID", "CONNECT_SOURCE_PHONE"))
    if instance and flow and source and phone:
        try:
            connect.start_outbound_voice_contact(
                InstanceId=instance, ContactFlowId=flow, SourcePhoneNumber=source,
                DestinationPhoneNumber=phone, Attributes={"message": message, **who},
            )
            metric("CallsPlaced", 1)
            return "Calling now"
        except ClientError as e:  # quota, unverified country, bad number
            print(json.dumps({"connect_error": str(e)}))
    if telegram(message, who["houseId"]):
        metric("CallsPlaced", 1)
        return "Sent on Telegram"
    metric("CallsFailed", 1)
    return "Could not reach"


def acknowledge(house_id: str, room_id: str, person: str, detail: str) -> None:
    """Someone is going to the room (app button or press 1): stops the calls and shows everyone who."""
    house.update_item(
        Key={"houseId": house_id, "sk": f"room#{room_id}"},
        UpdateExpression="SET ackAt = :t, ackBy = :m, alerted = list_append(if_not_exists(alerted, :none), :step)",
        ConditionExpression="attribute_exists(sk)",
        ExpressionAttributeValues={":t": now_ms(), ":m": person, ":none": [],
                                   ":step": [{"label": f"{person} is going to the room", "detail": detail, "status": "done"}]},
    )


def set_alerted(house_id: str, room_id: str, alerted: list) -> None:
    house.update_item(Key={"houseId": house_id, "sk": f"room#{room_id}"},
                      UpdateExpression="SET alerted = :a", ExpressionAttributeValues={":a": alerted})


def call(event):
    house_id, room_id, index = event["houseId"], event["roomId"], int(event["index"])
    rnd = int(event.get("round", 0))
    meta, rooms, members = load(house_id)
    room = rooms.get(room_id)
    if room is None:
        return {**event, "done": True}
    where = room_title(room.get("name", room_id))
    alerted = list(room.get("alerted", []))
    ppm = int(float(room.get("ppm", 0)))

    if index == 0 and rnd == 0:  # wake the rest of the house through their own room devices
        for other_id in rooms:
            if other_id == room_id:
                continue
            label = f"{room_title(rooms[other_id].get('name', other_id))} speaker"
            try:
                iot_data().update_thing_shadow(
                    thingName=f"{house_id}-{other_id}",
                    payload=json.dumps({"state": {"desired": {"announce": room_id}}}).encode(),
                )
                alerted.append({"label": label, "detail": "Asked to play the alert", "status": "done"})
            except ClientError as e:  # one missing device must not stop the calls
                print(json.dumps({"announce_error": str(e), "thing": f"{house_id}-{other_id}"}))
                alerted.append({"label": label, "detail": "Could not reach it", "status": "done"})

    people = contacts(meta, members)
    if not people:  # everyone is home and no neighbour: the speakers and phones are all we have
        text = f"{where}: CO {ppm} ppm. Everyone is home, so nobody is on the call list. Go to the room now."
        telegram(text, house_id)
        push(house_id, f"Danger: gas in {room.get('name', room_id)}", text, f"/#/alert/{room_id}")
        set_alerted(house_id, room_id, alerted)
        return {**event, "done": True}
    if index >= len(people):
        if rnd + 1 < ROUNDS and room.get("state") == "danger":
            index, rnd = 0, rnd + 1  # still in danger: start the list again
        else:
            log_event(house_id, room_id, "escalation", "Everyone on the list was tried")
            set_alerted(house_id, room_id, alerted)
            return {**event, "done": True}

    person = people[index]
    message = (f"{where} में CO {ppm} ppm है। खिड़की खोल दी गई है। तुरंत फ़ोन करें। अगर आप जा रहे हैं तो 1 दबाइए। "
               f"CO in {where} is {ppm} ppm. The window is open. Please call now. Press 1 if you are going.")
    result = place_call(person["phone"], message, {"houseId": house_id, "roomId": room_id, "person": person["name"]})
    alerted = [s for s in alerted if s.get("status") != "next"]
    for step in alerted:
        if step.get("status") == "now":
            step["status"], step["detail"] = "done", "No answer"
    alerted.append({"label": person["name"], "detail": result, "status": "now"})
    if index + 1 < len(people):
        alerted.append({"label": people[index + 1]["name"], "detail": "Next, if nobody answers in 2 min", "status": "next"})
    set_alerted(house_id, room_id, alerted)
    log_event(house_id, room_id, "call", f"{person['name']}: {result}")
    return {**event, "index": index + 1, "round": rnd, "done": False}


def check(event):
    room = house.get_item(Key={"houseId": event["houseId"], "sk": f"room#{event['roomId']}"}).get("Item", {})
    acknowledged = int(room.get("ackAt", 0)) >= int(event.get("startedAt", 0)) > 0
    return {**event, "done": acknowledged or room.get("state") == "safe"}


def give_up(event):
    """The state machine's catch: calling broke. Free the room so the next reading can start again, and say so."""
    house_id, room_id = event["houseId"], event["roomId"]
    house.update_item(Key={"houseId": house_id, "sk": f"room#{room_id}"},
                      UpdateExpression="SET escalation = :e", ExpressionAttributeValues={":e": ""})
    text = f"Calling family about {room_id} failed. Check the room now."
    log_event(house_id, room_id, "escalation", "Calling failed; the next reading will try again")
    telegram(text, house_id)
    push(house_id, "Calls failed", text, f"/#/alert/{room_id}")
    return {**event, "done": True}


def answered(event, _context):
    """Amazon Connect contact flow: the person pressed 1. Stops further calls, like "I'm going" in the app."""
    a = event["Details"]["ContactData"]["Attributes"]
    house_id, room_id, person = a["houseId"], a["roomId"], a.get("person", "Someone")
    acknowledge(house_id, room_id, person, "Pressed 1 on the call")
    log_event(house_id, room_id, "ack", f"{person} pressed 1 on the call and is going")
    return {"ok": "true"}  # Connect wants a flat map of strings


def handler(event, _context):
    return {"call": call, "check": check, "giveup": give_up}[event["action"]](event)
