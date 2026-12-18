"""Forward confirmed GPIO 34 samples from a USB ESP32. No flashing or ppm conversion."""
import argparse
import json
import re
from datetime import datetime, timezone
from time import monotonic

import serial

from simulator.publish_simulated_readings import connect, publish


def parse_adc(line):
    match = re.fullmatch(
        rb"(?:\d+ ms \| )?Raw (?:MQ-7 )?ADC: *(\d{1,4})(?: *\| *Voltage: *\d+(?:\.\d+)? V)?",
        line.strip())
    if match and int(match[1]) <= 4095:
        return int(match[1])
    return None


def hardware_message(raw, now):
    return dict(deviceId="device-001", timestamp=now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                sensor="xcluma-mq7", rawAdc=raw, adcResolution=12, analogPin=34,
                readingType="raw_adc", mode="hardware")


def live_samples(port, end, clock=monotonic):
    """Ignore queued USB bursts and require the sketch's one-second cadence."""
    port.reset_input_buffer()
    previous = None
    while clock() < end:
        raw = parse_adc(port.read_until(size=128))
        if raw is None:
            continue
        now = clock()
        gap = now - previous if previous is not None else 0
        previous = now
        if .75 <= gap <= 1.4:
            yield raw


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("port")
    parser.add_argument("--seconds", type=int, default=30)
    parser.add_argument("--aws", action="store_true", help="Only for a verified MQ-7 on GPIO 34")
    parser.add_argument("--confirmed-gpio34", action="store_true",
                        help="Confirm both the wire and running sketch use GPIO 34 with protected ADC input")
    args = parser.parse_args()
    if args.aws and not args.confirmed_gpio34:
        parser.error("Verify the sensor wiring, input voltage protection and sketch on GPIO 34 before using --confirmed-gpio34")
    if args.seconds < 1:
        parser.error("Use a positive duration")
    client = connect() if args.aws else None
    sent = 0
    try:
        port = serial.Serial(None, 115200, timeout=.4)
        port.port = args.port
        port.dtr = False
        port.rts = False
        port.open()
        with port:
            end = monotonic() + args.seconds
            previous = None
            for raw in live_samples(port, end):
                msg = hardware_message(raw, datetime.now(timezone.utc))
                if msg["timestamp"] == previous:
                    continue
                if client:
                    publish(client, msg)
                print(json.dumps(msg) if client else f"{msg['timestamp']} ADC {raw}", flush=True)
                previous = msg["timestamp"]
                sent += 1
    finally:
        if client:
            client.disconnect()
            client.loop_stop()
    if not sent:
        raise SystemExit("No valid ADC lines received")


if __name__ == "__main__":
    main()
