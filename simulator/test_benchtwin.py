from pathlib import Path
import zlib

import pytest

from simulator.benchtwin import stages

ROOT = Path(__file__).resolve().parents[1] / "firmware" / "benchtwin"


def test_export_matches_compiled_sketch():
    body, footer = (ROOT / "Angithi-Core.btw").read_bytes().split(b"@END ")
    assert footer.strip() == f"parts=5 wires=10 crc32={zlib.crc32(body):08X}".encode()
    circuit, code = body.decode().split("@CODE lang=arduino lines=")
    assert circuit.count("@WIRE ") == 10 and circuit.count("@PART ") == 5
    assert "rgb-led" not in circuit and "servo" not in circuit and "buz-" not in circuit
    count, *lines = code.splitlines()
    assert int(count) == len(lines)
    assert [line[2:] for line in lines] == (ROOT / "Core/Core.ino").read_text().splitlines()


def test_sweep_and_return():
    text = "\n".join(f"Gas Sensor | RAW: {n}" for n in
                     (450, 460, 853, 950, 1420, 1800, 1900, 2327, 1750, 1749, 890, 800, 799))
    assert stages(text) == [(460, "Baseline"), (1420, "Watch"), (2327, "Act"),
                            (890, "Watch"), (799, "Baseline")]


def test_sim_labels():
    assert stages("SIM | RAW: 2327 | HIGH\nSIM | RAW: 455 | BASELINE") == [
        (2327, "Act"), (455, "Baseline")]
    assert stages("SIM | RAW: 2327 | ACT") == [(2327, "Act")]


@pytest.mark.parametrize("bad", ["Raw MQ-7 ADC: 400", "Gas Sensor | RAW: 4095",
                                  "SIM | RAW: 0 | CHECK ADC", "SIM | RAW: 480 | ACT",
                                  "SIM | RAW: 700 | BASELINE\nGuru Meditation Error"])
def test_invalid_replay(bad):
    with pytest.raises(ValueError):
        stages(bad)


def test_window_project_preserves_core_and_embeds_servo_sketch():
    body, footer = (ROOT / "Angithi-Window.btw").read_bytes().split(b"@END ")
    assert footer.strip() == f"parts=6 wires=13 crc32={zlib.crc32(body):08X}".encode()
    circuit, code = body.decode().split("@CODE lang=arduino lines=")
    assert circuit.count("@PART ") == 6 and circuit.count("@WIRE ") == 13
    core = (ROOT / "Angithi-Core.btw").read_text()
    for line in core.splitlines():
        if line.startswith(("@WIRE ", "@PART ")):
            assert line in circuit
    assert '@PART u27 servo ' in circuit
    assert 'to="u19|D18"' in circuit
    count, *lines = code.splitlines()
    assert int(count) == len(lines)
    assert [line[2:] for line in lines] == (ROOT / "Window/Window.ino").read_text().splitlines()
    assert stages("SIM VENT | OPEN 90\nSIM | RAW: 2327 | ACT") == [(2327, "Act")]
