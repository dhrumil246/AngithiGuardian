"""Build a simulation copy from observed BenchTwin terminals or check a re-export."""
import argparse
import json
from pathlib import Path
import re
import zlib


def load(path):
    text = path.read_text(encoding="utf-8-sig")
    if text.startswith("%BTW 1"):
        body, _, end = text.rpartition("@END ")
        checksum = re.search(r"crc32=([0-9a-fA-F]{8})", end)
        if not checksum or zlib.crc32(body.encode()) != int(checksum[1], 16):
            raise ValueError("Invalid project checksum")
        parts = {}
        for block in body.split("@PART ")[1:]:
            uid, kind, _ = block.split(maxsplit=2)
            ohms = re.search(r"\bohms=([0-9.]+)", block)
            parts[uid] = (kind, float(ohms[1]) if ohms else None)
        wires = re.findall(r'@WIRE from="([^"]+)" to="([^"]+)"', body)
    else:
        data = json.loads(text)
        parts = {p["uid"]: (p["type"], p["props"].get("ohms")) for p in data["parts"]}
        wires = [(w["a"], w["b"]) for w in data["wires"]]
    return parts, wires


def terminals(parts, wires):
    ids = {uid for uid, (kind, _) in parts.items() if kind == "res"}
    pins = {pin for edge in wires for endpoint in edge
            for uid, pin in [endpoint.split("|", 1)] if uid in ids}
    if len(pins) != 2:
        raise ValueError("Need both resistor terminal IDs in the exported wires")
    if pins != {"1", "2"}:
        raise ValueError("BenchTwin 3.81.06 resistor pins must be 1 and 2")
    return sorted(pins)


def verify(parts, wires):
    left, right = terminals(parts, wires)
    (board,) = [uid for uid, (kind, _) in parts.items() if kind == "esp32"]
    (gas,) = [uid for uid, (kind, _) in parts.items() if kind == "mq2"]
    resistors = [uid for uid, spec in parts.items() if spec == ("res", 10000)]
    if len(resistors) != 2 or len(parts) != 4 or len(wires) != 6:
        raise ValueError("Expected two 10k resistors, four parts and six wires")
    nets = {}
    for a, b in wires:
        net = nets.get(a, {a}) | nets.get(b, {b})
        for endpoint in net:
            nets[endpoint] = net
    power = {board+"|VIN", gas+"|VCC"}
    ground = {board+"|GND", gas+"|GND"}
    signal = {gas+"|AO"}
    mid = {board+"|D34"}
    actual = {frozenset(n) for n in nets.values()}
    if len(actual) != 4 or power not in actual:
        raise ValueError("Missing or shorted net")
    ends = []
    for uid in resistors:
        pair = {uid+"|"+left, uid+"|"+right}
        if len(pair & nets.get(board+"|D34", set())) != 1:
            raise ValueError("D34 must meet one end of each resistor")
        mid.update(pair & nets[board+"|D34"])
        ends.append((pair - mid).pop())
    if mid not in actual or not any(signal | {a} in actual and ground | {b} in actual
                                   for a, b in (ends, ends[::-1])):
        raise ValueError("Incorrect AO, midpoint or ground connection")


def build(sample, output):
    parts, wires = load(sample)
    first, second = terminals(parts, wires)
    body = sample.read_text(encoding="utf-8-sig").split("@END ")[0]
    if not body.startswith("%BTW 1") or len(wires) != 4:
        raise ValueError("Expected the four-wire partial .btw export")
    edges = [
        ("u20|AO", "u21|"+second, "#ef6c00"),
        ("u21|"+first, "u22|"+second, "#00897b"),
        ("u21|"+first, "u19|D34", "#00897b"),
        ("u22|"+first, "u19|GND", "#222"),
    ]
    expected = [("u20|VCC", "u19|VIN"), ("u20|GND", "u19|GND")]
    expected.extend((a, b) for a, b, _ in edges[:2])
    if set(map(frozenset, wires)) != set(map(frozenset, expected)):
        raise ValueError("Partial wiring differs from the Angithi reference")
    verify(parts, wires + [(a, b) for a, b, _ in edges[2:]])
    for a, b, color in edges[2:]:
        body += f'@WIRE from="{a}" to="{b}" color="{color}"\n'
    body += f"@END parts=4 wires=6 crc32={zlib.crc32(body.encode()):08X}\n"
    with output.open("xb") as file:
        file.write(body.encode())
    verify(*load(output))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample", type=Path)
    parser.add_argument("--build", type=Path, help="New .btw file to create")
    args = parser.parse_args()
    if args.build:
        build(args.sample, args.build)
    else:
        verify(*load(args.sample))
    print("Divider netlist passed. Check the imported circuit in BenchTwin.")
