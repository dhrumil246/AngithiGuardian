# BenchTwin · input rehearsal

Open [the interactive divider](rehearsal.html) locally to check the expected voltage before connecting virtual wires. It runs independently of BenchTwin. Select 4.7 V to match the screenshot.

Save any unsaved work first. Import [Angithi-ADC.btw](Angithi-ADC.btw) into BenchTwin. The export uses the mq2 model with catalog SKU s-mq7-m. Use it to exercise the ADC path only. Its response cannot establish how the physical MQ-7 behaves.

Check for four parts and six wires. Verify each connection below before running. The original export left R1 unused, so the resistor terminal IDs A/B are provisional. If wires disappear or the import fails, [Angithi-layout.btw](Angithi-layout.btw) contains the same four parts with only the two original power wires. Add the four signal connections manually. Both projects use the separate sketch in step 2.

## Virtual connections

The original connected export had AO on D4 and DO on D5. Both direct wires are removed in the copies. Keep the virtual power and common ground. Leave DO unconnected. A, B and C below mark electrical junctions, independent of the part terminal names. For a virtual breadboard use three separate connected strips.

~~~text
Gas 1 AO ── A ──[10 kΩ]── B ──[10 kΩ]── C ── GND
                          │
                       ESP32 D34

Gas 1 GND ────────────────────────────────── ESP32 GND
~~~

Strip A contains the AO jumper and first resistor lead. B joins the other lead of that resistor, one end of the second resistor and D34. C joins the free end to ground. No other connection should feed B. Leaving DO unused may prompt a simulator-specific warning. Never connect it directly just to clear a warning.

## Checks

1. Confirm no direct 4.7 V warning remains on D34 or D5. Check the divider midpoint in the simulator if available. For an ideal equal divider, midpoint voltage is half of measured AO relative to ground. At 4.7 V expect 2.35 V. At 5 V expect 2.50 V. Actual readings can differ with loading.
2. Load SignalCheck/SignalCheck.ino in the ESP32 sketch editor. Start simulation. Open the serial monitor at 115200 baud. Expect one SIMULATED line per second.
3. Use only virtual controls. Hold gas input steady, raise it and return it. Verify raw counts move up and back toward the baseline. Persistent zero, saturation or lack of response warrants checking wiring, simulated resistor support and whether AO is actually variable.
4. Only after the ADC path works, add a simulated I²C OLED if available. Test separately with the bench sketch. Keep the model's MQ-2 data out of the physical MQ-7 channel.

This rehearsal does not verify the physical power supply, module pin order, heater cycle, sensor identity, voltage limits or calibration. Do not reproduce the screenshot on hardware. Leave the real board disconnected while testing.
