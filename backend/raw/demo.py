"""Fixed simulation only. Neither caller controls the topic or readings."""
import json
import os
import time
from datetime import datetime, timezone

import boto3
from boto3.dynamodb.conditions import Key

TOPIC = "angithi/guardian/device-001/telemetry"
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
        table.put_item(Item={"deviceId":"replay-lock","timestamp":"night","expires":now+65},
                       ConditionExpression="attribute_not_exists(deviceId) OR #ttl < :now",
                       ExpressionAttributeNames={"#ttl":"expires"},
                       ExpressionAttributeValues={":now":now})
    except table.meta.client.exceptions.ConditionalCheckFailedException:
        return {"statusCode":409, "body":"Replay in progress. Wait a minute before restarting."}
    boto3.client("lambda").invoke(FunctionName=os.environ["WORKER"], InvocationType="Event",
                                  Payload=json.dumps({"start":now}).encode())
    return {"statusCode":202, "body":"Starting simulated night"}


def run(event, context):
    if time.time() - event["start"] > 10:
        return
    table = boto3.resource("dynamodb").Table(os.environ["TABLE"])
    iot = boto3.client("iot-data")
    for raw, stage in SCENARIOS["night"]:
        if hardware_active(table):
            return
        msg = reading(raw, stage, datetime.now(timezone.utc))
        iot.publish(topic=TOPIC, qos=1, payload=json.dumps(msg).encode())
        time.sleep(1)
