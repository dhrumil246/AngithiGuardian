import argparse
import json
import time
from datetime import datetime, timezone
from backend.raw.demo import SCENARIOS, TOPIC, reading
from pathlib import Path
from threading import Event

THING = "AngithiGuardian_ESP32"
CONFIG = Path(__file__).resolve().parents[1] / ".local"


def connect():
    import paho.mqtt.client as mqtt
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=THING)
    ready = Event()

    def connected(client, userdata, flags, reason, properties):
        if not reason.is_failure:
            ready.set()

    client.on_connect = connected
    client.tls_set(str(CONFIG / "ca.pem"), str(CONFIG / "device.pem"), str(CONFIG / "device.key"))
    client.connect((CONFIG / "endpoint").read_text().strip(), 8883)
    client.loop_start()
    if not ready.wait(12):
        client.loop_stop()
        raise TimeoutError("IoT Core did not accept MQTT connection")
    return client


def publish(client, payload):
    result = client.publish(TOPIC, json.dumps(payload), qos=1)
    result.wait_for_publish(timeout=10)
    if not result.is_published():
        raise TimeoutError("No broker acknowledgement")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("scenario", choices=SCENARIOS)
    parser.add_argument("--aws", action="store_true", help="Publish via MQTT instead of stdout only")
    args = parser.parse_args()
    client = connect() if args.aws else None
    try:
        for value, stage in SCENARIOS[args.scenario]:
            message = reading(value, stage, datetime.now(timezone.utc))
            if client:
                publish(client, message)
            print(json.dumps(message), flush=True)
            time.sleep(1)
    finally:
        if client:
            client.disconnect()
            client.loop_stop()
