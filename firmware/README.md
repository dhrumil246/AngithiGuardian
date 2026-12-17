# Room device firmware (ESP32)

One device per bedroom. It protects the room on its own, with or without Wi-Fi, and reports to AWS IoT Core.

## What it does

| CO level | The device |
|---|---|
| Below 35 ppm | Green light. Plays the bedtime warning once if the door has been closed with the angithi lit for a minute |
| Watch, 35 ppm | Amber light, says "open the window a little" once |
| Act, 70 ppm | Opens the window vent, turns the fan on, cuts the heater relay, beeps and says "wake up, press the button" every few seconds |
| Danger, 150 ppm | Siren and "leave the room now" |

- **"I'm awake" button:** silences the alarm for 5 minutes and tells the family someone is up. It sounds again if CO is still high.
- **Stepping down:** a lower level must hold for 2 minutes before the device steps down. The vent stays open until the air has been under 20 ppm for 5 minutes. The heater stays cut until the family admin turns it back on from the app (or the device restarts), and never while CO is at 70 ppm or more.
- **Restarts:** a cut heater stays cut across a restart. During the 3-minute warm-up a reading of 70 ppm or more is still acted on, so a power blip in the middle of an alarm doesn't leave the room unguarded.
- **Warm-up and faults:** for the first 3 minutes the sensor warms up (blue light). After that, no reading for 10 s is a fault: purple light and one chirp a minute, like a smoke alarm. A broken device never looks safe.
- **From the cloud (device shadow):**
  - `vent` and `fan`: the app's buttons hold the vent open or the fan on for 10 minutes.
  - `heater`: the admin's "Turn the heater back on".
  - `selftest`: runs the self-test (vent with the flap switch, fan, relay, speaker, then a button press within a minute). The 9 PM schedule triggers it too, and every result shows on the device health screen.
  - `announce`: another room is in danger, so the device plays the alert 3 times.
- **Telemetry:** published every 5 s and at once on any change. The format is in `backend/README.md`.

## Wiring (ESP32 DevKit)

| Part | Pin |
|---|---|
| ZE07-CO TX / RX | 16 / 17 (UART2; 32/33 on WROVER boards) |
| MQ-2 analog, through a 10k/20k divider | 34 |
| Angithi NTC thermistor (optional) | 35 |
| Battery, through a 1:1 divider (optional) | 39 |
| Door reed switch, to GND | 13 |
| Vent flap reed switch, to GND | 14 |
| "I'm awake" button, to GND | 27 |
| SG90 vent servo | 18 |
| Fan MOSFET or relay | 19 |
| Heater relay | 23 |
| Active buzzer | 21 |
| WS2812 LED | 4 |
| MAX98357 BCLK / LRC / DIN | 26 / 25 / 22 |

All pins, servo angles, the angithi threshold and timings are in `include/config.h`. Tune the servo angles and `ANGITHI_LIT_RAW` on the real hardware.

## Set up a device

Needs [PlatformIO](https://platformio.org/install/cli) and the AWS CLI.

1. Register the device as in `backend/README.md` ("Register a room device"), then write its secrets (`include/secrets.h` is git-ignored):
   ```bash
   tools/make_secrets.sh sharma-papa papa.cert.pem papa.private.key
   ```
2. Make the Hindi voice clips with Polly and put them on the device:
   ```bash
   tools/make_voice.sh && pio run -t uploadfs
   ```
3. Flash and watch the log:
   ```bash
   pio run -t upload && pio device monitor
   ```
4. On first boot the device opens a Wi-Fi network called `AngithiGuardian-setup`. Join it from a phone and pick the home Wi-Fi. The room is protected while setup is open.

Without `secrets.h` the firmware still builds and protects the room, but never connects to AWS.

## Checks

The alarm logic and the CO sensor parser run on a laptop:

```bash
c++ -std=c++17 -I src test/logic_test.cpp -o test/logic_test && test/logic_test
```
