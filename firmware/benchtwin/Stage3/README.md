# Stage 3 simulation

Open Angithi-Stage3-RGB.btw in BenchTwin. The sketch is embedded. The original ten connections remain intact. The project starts at 10% virtual gas. Check for 11 parts and 17 wires before running. The LED part is rgb-led-3mm-ca. Its four terminal names R, G, B and COM are unverified because the original had no LED wires. Check the connections by label.

| Virtual RGB channel | Connection |
| --- | --- |
| Red | D25 through R3 (330 ohms) |
| Green | D26 through R4 (330 ohms) |
| Blue | D27 through R5 (330 ohms) |
| Common anode | 3V3 |

### If the RGB LED stays dark

Save the current bench as a new .btw file before testing. In that export look for four @WIRE lines touching the LED (u24 in the original project), including the common leg to 3V3. There should also be three wires from D25, D26 and D27 to the resistors. Count the saved wires after import, since the source file alone cannot establish that BenchTwin recognized them.

To keep any manual wiring corrections, paste [ColorTest](../ColorTest/ColorTest.ino) into a copy of the current project. Alternatively open [the isolated test](../Angithi-RGB-test.btw) with the original proposed wiring. The serial monitor should show RED, GREEN, BLUE and OFF for two seconds each, repeating. The OLED stays idle. If the serial messages advance while the LED is dark, inspect the LED connections and BenchTwin pin timeline. Only the named output should be LOW during each colour, with all three HIGH during OFF.

### Sensor test

If the LED wires disappear, use Angithi-Stage3-OLED.btw with the original 9 parts and 10 wires to test the screen separately. Both variants run the same code. The OLED sketch assumes SSD1306 at 0x3C and Adafruit GFX support. Serial output is at 115200. The buzzer and servo stay disconnected. No network, calls or actuator commands.

Run 10%, 50%, 90%, 10% for five seconds each. Expect BASELINE (green), WATCH (red and green), HIGH (red), BASELINE. Raw counts enter WATCH at 950 and HIGH at 1900, leaving HIGH below 1750 and WATCH below 800. The endpoints 0 and 4095 override the display with CHECK ADC (blue). These are simulation bands selected from a recorded sweep. They have no ppm or safety meaning.

For an independent ESP32 compilation run `pio run -d Stage3` from the parent directory. No upload is needed.
