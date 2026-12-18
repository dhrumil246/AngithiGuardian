# Display and RGB bench test

This standalone sketch runs a timed drill. It never reads a gas sensor, connects to AWS, dials a phone or drives a motor. Flashing it replaces the current sketch. Keep a restorable copy before uploading.

## Before power

1. Disconnect USB. Remove the MQ module and leave motors and other peripherals disconnected.
2. Confirm the display is a four-pin I²C SSD1306 128×64 module compatible with 3.3 V supply and logic. Follow printed labels, since pin order varies. A matching address alone does not identify the controller.
3. Connect GND to GND, VCC to 3V3, SDA to D21 and SCL to D22. Use an I²C module with pull-ups to 3.3 V.
4. Start with the OLED-only build. RGB builds assume a bare four-lead LED. Confirm the common terminal and individual colour pins first. Connect red, green and blue through **separate 330 Ω resistors** to D25, D26 and D27 respectively. Connect the common cathode to ground or the common anode to 3V3, as appropriate. Never connect the common pin to 5 V.

## Build and check

Run from this directory with PlatformIO. The first command only compiles. The second writes the board and requires the correct serial port.

```powershell
pio run -e oled
pio run -e oled -t upload --upload-port COM3
pio device monitor --port COM3 -b 115200
```

Replace `oled` with `rgb_cathode` or `rgb_anode` once verified. The sketch probes 0x3C and 0x3D, with serial output available if neither answers. Switch off power before changing wires.

| Key | Screen | LED target | Automatic duration |
|---|---|---|---|
| 0 | Ready | Green | 5 s |
| 1 | Watch | Yellow | 5 s |
| 2 | Act | Orange | 9 s |
| 3 | Call | Red | 14 s |
| 4 | Reset | Blue | 5 s |

Type a digit to hold the display, A to resume from Ready or I to repeat the address check. The names and timings refer only to the demonstration. The rotating fan and ringing marks are graphics. Leave the serial bridge stopped during this test.
