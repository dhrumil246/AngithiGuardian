from datetime import datetime, timezone

from backend.raw.handler import validate
from simulator.serial_bridge import hardware_message, parse_adc


def test_both_sketches():
    assert parse_adc(b"Raw ADC: 1008 | Voltage: 0.812 V\r\n") == 1008
    assert parse_adc(b"5400 ms | Raw MQ-7 ADC: 4095") == 4095
    assert parse_adc(b"Raw ADC: 0") == 0
    for line in [b"rst:0x1", b"Raw ADC: 4096", b"Raw ADC: -1", b"Raw ADC: 10 ppm"]:
        assert parse_adc(line) is None


def test_hardware_contract():
    now = datetime.now(timezone.utc)
    msg = hardware_message(1008, now)
    validate(msg, now)
    assert msg["mode"] == "hardware" and "demoStage" not in msg
