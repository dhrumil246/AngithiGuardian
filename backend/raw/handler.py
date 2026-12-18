import base64
import json
import logging
import os
from datetime import datetime, timezone, timedelta

import boto3
from boto3.dynamodb.conditions import Key

FIXED = dict(deviceId="device-001", sensor="xcluma-mq7", adcResolution=12,
             analogPin=34, readingType="raw_adc")
FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def validate(data, now):
    expected = FIXED
    if isinstance(data, dict) and data.get("mode") == "hardware" and data.get("sensor") == "mq2":
        expected = dict(FIXED, sensor="mq2")
    if not isinstance(data, dict) or any(type(data.get(k)) is not type(v) or data[k] != v
                                         for k, v in expected.items()):
        raise ValueError("metadata")
    fields = set(FIXED) | {"rawAdc", "timestamp", "mode"}
    if data.get("mode") == "simulated":
        fields.add("demoStage")
        if data.get("demoStage") not in ("Baseline", "Watch", "Act", "Call", "Recovery"):
            raise ValueError("stage")
    elif data.get("mode") != "hardware":
        raise ValueError("mode")
    if set(data) != fields or type(data["rawAdc"]) is not int or not 0 <= data["rawAdc"] <= 4095:
        raise ValueError("fields")
    stamp = datetime.strptime(data["timestamp"], FORMAT).replace(tzinfo=timezone.utc)
    if stamp.strftime(FORMAT) != data["timestamp"] or stamp > now + timedelta(seconds=10):
        raise ValueError("timestamp")


def table():
    return boto3.resource("dynamodb").Table(os.environ["TABLE"])


def recent(db, before=None):
    condition = Key("deviceId").eq("device-001")
    if before:
        condition &= Key("timestamp").lt(before)
    return db.query(KeyConditionExpression=condition, ScanIndexForward=False,
                    ConsistentRead=True, Limit=1 if before else 120)["Items"]


def ingest(event, context):
    now = datetime.now(timezone.utc)
    try:
        data = json.loads(base64.b64decode(event["data"], validate=True))
        validate(data, now)
    except (ValueError, KeyError, TypeError, RecursionError):
        logging.warning("Rejected invalid telemetry")
        return "invalid"

    db = table()
    previous = recent(db, data["timestamp"])
    trend = "Pending"
    if previous and previous[0]["mode"] == data["mode"] and previous[0]["sensor"] == data["sensor"]:
        prior = previous[0]
        gap = datetime.strptime(data["timestamp"], FORMAT) - datetime.strptime(prior["timestamp"], FORMAT)
        if gap.total_seconds() <= 15:
            delta = data["rawAdc"] - prior["rawAdc"]
            trend = "Rising" if delta > 0 else "Falling" if delta < 0 else "Steady"
    item = dict(data, trend=trend, status=data.get("demoStage", "Monitoring"),
                receivedAt=now.strftime(FORMAT), expires=int(now.timestamp()) + 604800)
    try:
        db.put_item(Item=item, ConditionExpression="attribute_not_exists(deviceId)")
    except db.meta.client.exceptions.ConditionalCheckFailedException:
        return "duplicate"
    return "stored"


def timeline(db):
    """Preserve the scripted sample, but suppress the simulated Call after an Act response."""
    rows = list(reversed(recent(db)))
    awake = None
    previous = None
    for row in rows:
        stamp = datetime.strptime(row["timestamp"], FORMAT)
        if (row["mode"] != "simulated" or row["status"] not in ("Act", "Call", "Recovery")
                or previous is None or (stamp - previous).total_seconds() >= 15):
            awake = None
        previous = stamp
        if row.get("awakeAt"):
            awake = row["awakeAt"]
        if awake:
            row["awakeAt"] = awake
            if row["status"] == "Call":
                row["status"] = "Act"
    return rows


def history(event, context):
    return {"statusCode": 200, "headers": {"Content-Type": "application/json", "Cache-Control": "no-store"},
            "body": json.dumps(timeline(table()), default=int)}


def acknowledge(event, context):
    """Record a simulated family response. No capability to alter hardware."""
    db = table()
    rows = timeline(db)[::-1]
    body = event.get("body") or ""
    occupant = body.startswith("awake:")
    stage = "Act" if occupant else "Call"
    field = "awakeAt" if occupant else "acknowledgedAt"
    incident = None
    for row in rows:
        if row["mode"] != "simulated" or row["status"] != stage or row["demoStage"] != stage:
            break
        incident = row["timestamp"]
    if incident is None or body != ("awake:" if occupant else "") + incident:
        return {"statusCode": 409, "body": "No matching simulation"}
    age = datetime.now(timezone.utc) - datetime.strptime(rows[0]["timestamp"], FORMAT).replace(tzinfo=timezone.utc)
    if age.total_seconds() >= 15:
        return {"statusCode": 409, "body": "Simulation expired"}
    db.update_item(Key={"deviceId": "device-001", "timestamp": incident},
                   UpdateExpression=f"SET {field} = if_not_exists({field}, :now)",
                   ConditionExpression="attribute_exists(deviceId)",
                   ExpressionAttributeValues={":now": datetime.now(timezone.utc).strftime(FORMAT)})
    return {"statusCode": 200, "body": "Simulated response recorded"}
