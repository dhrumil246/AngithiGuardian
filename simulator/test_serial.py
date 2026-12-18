from datetime import datetime, timezone

from backend.raw.handler import validate
from simulator.serial_bridge import hardware_message, parse_adc, live_samples
import pytest


def test_unconfirmed_pin_blocks_cloud(monkeypatch):
    from simulator.serial_bridge import main
    monkeypatch.setattr("sys.argv", ["serial_bridge", "COM3", "--aws"])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2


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
    validate(dict(msg, sensor="mq2"), now)
    with pytest.raises(ValueError):
        validate(dict(msg, sensor="unknown"), now)
    with pytest.raises(ValueError):
        validate(dict(msg, sensor="mq2", mode="simulated", demoStage="Watch"), now)


def test_buffered_burst_and_resume():
    class Port:
        def reset_input_buffer(self):
            self.frames = iter([(0, 30), (.01, 30), (.02, 30), (1, 0), (2, 1), (6, 2), (7, 3)])
            self.now = 0

        def read_until(self, size):
            self.now, raw = next(self.frames)
            return f"Raw ADC: {raw}".encode()

    port = Port()
    assert list(live_samples(port, 7, lambda: port.now)) == [0, 1, 3]
