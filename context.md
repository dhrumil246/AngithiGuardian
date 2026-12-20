# Angithi Guardian | Agent handoff

Updated 20 December 2026. Start in the AngithiGuardian checkout inside AWS-WinterHacks. Read the parent plan and original PDF for the design, then use [the runbook](docs/replay.md) and [test evidence](docs/test-results.md) for the current build. Check git status and the latest commits before editing. Other team members also work on this branch.

## Current demo

- The owner dropped the physical servo window on 19 December after the Uno test showed no rotation. Leave the actuator disconnected. The dashboard room illustrates the concept. No buzzer, relay or ventilation action is verified. Video and upload are deferred.
- The live MQ-2 sends raw readings directly over Wi-Fi. The owner saw both lines of the AWS display test on the OLED. On 20 December the hosted dashboard armed with a baseline of 145 and returned to Monitoring on cancellation. The daily call counter stayed at zero. A single spike to 2833 at 04:26:49 UTC merits a wiring check before staging.
- Twilio is configured. Use **Arm sensor · no calls** or **Run the night · no calls** by default. Never place test calls without fresh authorization and recipient consent. The separate live buttons require per-run confirmation. Disarm stops further escalation and asks Twilio to terminate a known active call. Hang-up is best effort. Never dial emergency services.
- The 19 December owner-run phone drill received a keypad response from the second contact. That run preceded the OLED update and the new controls. Use separate internet access from the receiving phones. A data gap occurred in that run.
- For the next rehearsal verify fresh readings, the phone-free controls and both screens. For scripted replay disconnect the publisher first and wait 30 seconds. Watch, Act, Call and Recovery can be rehearsed without gas exposure. The final integrated run with real calls and OLED remains unverified.

## Hardware on the bench

The active target is `firmware/mq7/` with **--mq2** selected at provisioning. The folder and web build mode retain their historical names. Classic 30-pin ESP32 dev board, CP210x, last COM3 at 115200 baud. Separate 30-row breadboard. The owner confirmed the layout matches `docs/wiring/MQ7-VIN.png`, with the MQ-2 substituted and the OLED added. Verify actual pin labels before moving anything. Power down USB and any external supply before rewiring.

| Connection | Current physical layout |
|---|---|
| Gas module | VCC to USB-powered ESP32 VIN, measured 4.96 V on this particular board. GND to E15. AO to E5. DO left open. The old D2/D15 wiring is obsolete. |
| Divider | Two 10 kΩ resistors. R1 C5 to C10, R2 D10 to D15. E10 to D34 (ADC1). ESP32 GND to A15. B5, B10 and B15 are probe points for AO, divided signal and ground. Never put 5 V AO straight on D34. |
| OLED | Four-pin I²C, VCC to 3V3, GND to GND, SCK to D22, SDA to D21. Driver assumes SSD1306 128×64. Probes 0x3C and 0x3D. A serial `?` at 115200 requests OLED and MQTT state on this sketch. An ACK alone does not prove pixels are visible. |
| Actuator | Actual servo label **MG90S**, orange signal intended for D18, red supply, brown ground. No active servo code in the deployed sketch. No buzzer. |
| Other parts | Multimeter, resistors, LEDs including RGB, brushless fan reported. No confirmed MOSFET driver, reed switch/magnet, speaker/amplifier or pushbutton. A phone acknowledgement is the demo substitute. Reconfirm anything else. |

The original MQ-7 produced mostly 0 with occasional 1–3 counts. The owner measured about 0.162 V at AO and 0.080 V after division. The low signal is consistent with the ADC floor. A faulty MQ-7 was never established. The MQ-2 initially fell from around 817 toward 200 and later lower. Early readings after the swap still carried the old MQ-7 tag until the new firmware was flashed. Exclude that interval from sensor analysis. Neither these counts nor the signal warning bands establish CO levels, air quality or safety. The MQ-2 is a diagnostic gas sensor. Keep all hazard scenarios explicitly simulated. **No combustion, incense, smoke or CO generation in or near the foam model.** Never rely on this prototype for life safety.

## Active architecture and source map

[Hosted dashboard](https://demo.dizlyvz2hi0rf.amplifyapp.com) · Mumbai `ap-south-1` · AWS CLI profile `angithi` · CloudFormation stack `angithi-raw` · Amplify branch `demo`.

1. `firmware/mq7/src/main.cpp` samples GPIO34 once per second, updates the OLED independently and uses a separate network task, NTP, TLS and a latest-sample queue. Wi-Fi and broker retries back off. Unsynchronized or old queued readings are dropped. Online/offline status is non-retained. OLED MQTT status is local client state. Verify cloud delivery separately.
2. AWS IoT Core Thing/client ID `AngithiGuardian_ESP32`. Telemetry topic `angithi/guardian/device-001/telemetry` and sibling `/status`. One client per ID. Do not run the USB bridge or certificate simulator alongside this firmware. They compete for that ID. The older serial bridge parses MQ-7 or generic lines and hardcodes MQ-7 metadata. Avoid it for MQ-2.
3. `backend/raw.yaml` defines the SAM stack. `backend/raw/handler.py` validates telemetry and stores readings in DynamoDB. `backend/raw/demo.py` manages the session, OLED alerts, scripted replay, relative MQ-2 thresholds, phone budget and family chain. The firmware subscribes to the sibling `/alert` topic. A successful publish alone cannot confirm a visible display.
4. Cognito protects the API Gateway dashboard routes. `GET /readings?view=dashboard` returns rows and control state. `POST /arm` and `POST /replay` accept `fake` for rehearsals. Send `off` to /arm to cancel either type. `/acknowledge` handles occupant responses and `/voice/answer` handles family responses in the app. Signed Twilio callbacks record phone outcomes. Each session allows one chain. New escalation requires connectivity and a valid session within the chain deadline.
5. Amplify hosts React/Vite in `web/src/RawMonitor.tsx`, `NightRoom.tsx` and `styles/raw.css`. Hardware uses the mq2 sensor tag. Simulated samples retain the original MQ-7 tag and an explicit demo stage. The warning bands and arming checks serve different purposes. See the runbook for the thresholds.
6. The **separate full-device concept** lives in `firmware/src/`, `firmware/include/config.h`, `backend/template.yaml`, `backend/src/` and the default web mode. It includes assumptions about additional sensors, relays, local audio and escalation. It is not the deployed raw workflow. Its buzzer and audio pin choices conflict with current OLED GPIO21 and GPIO22. Do not blindly flash it. See `docs/architecture/demo.svg`, `full-device.svg` and `Angithi-Architecture.pdf` in that directory.

## Operator commands

Run these in PowerShell on the owner's PC. Paths assume the existing checkout. If moving machines, install dependencies from `requirements-demo.txt`, PlatformIO, browser dependencies and web lockfile, and arrange authorized credentials separately.

```powershell
# From AWS-WinterHacks
Set-Location .\AngithiGuardian
$py = '..\.venv\Scripts\python.exe'
git status -sb
git log -1 --oneline
& $py -m serial.tools.list_ports
# Read-only hosted observation. Requires configured local files and a running board.
& $py -m simulator.check_hardware --sensor mq2 --seconds 60
```

The observer launches headless Chromium, signs in to the configured demo, waits for at least five new samples, compares the latest value and label, then writes `build/hardware-monitor.png`. If no data, check power, port, actual network, clock sync, MQTT and dashboard freshness. Prior Wi-Fi status 1 meant network unavailable. The board joins an existing 2.4 GHz network. A serial backlog can contain duplicate lines, so clear buffers and check timing. Do not reset a live demo without coordination.

```powershell
# Local checks. No upload or AWS deployment.
& $py -m pytest simulator backend/tests -q
& $py -m simulator.setup_wifi --mq2
& $py -m simulator.check_adc_ui
& $py -m simulator.check_call_controls
& $py -m simulator.check_chain_ui
Push-Location web
npm.cmd run lint
npm.cmd run build -- --mode mq7
Pop-Location
```

- `simulator.setup_wifi --mq2` alone uses dummy credentials. **Only when an upload is intended**, run `& $py -m simulator.setup_wifi --mq2 --port COM3` after confirming port and closing serial monitors. The local terminal requests the Wi-Fi name and hidden password, builds a temporary project and waits for the operator to type FLASH. It replaces the sketch and stores credentials in board flash. Omission of --mq2 selects MQ-7. The project copy includes src and generated secrets.h, so check the helper if adding extra include files. Normal exit removes the temporary build.
- Offline frontend rehearsal uses `& $py -m simulator.local` and, in a separate terminal inside web, `npm.cmd run dev -- --mode mq7 --strictPort` with cloud settings unset. Existing `web/.env.mq7.local` may point to production. Check configuration before testing. The local mobile fixture script supplies its own environment.
- Deployment is unnecessary for ordinary checks. For intended changes verify the current identity privately via `aws sts get-caller-identity --profile angithi`, account, region, budget, stack ownership, template diff and build configuration. A previous CLI session used root. Prefer a limited deployment identity. If expired, let the owner complete the browser sign-in for `aws login --profile angithi --region ap-south-1`. Never paste sign-in links, credentials or tokens into chat.
- For approved frontend-only publication, build in mq7 mode against the correct environment, then from repository root run `& $py -m simulator.host --frontend-only`. The current full publication command `& $py -m simulator.host --calls twilio` can change CloudFormation and Amplify. `simulator.deploy` can provision resources and credentials. Inspect changes first. Never use these as diagnostic probes. Costs and remaining hackathon credits are unverified.
- Keep `.local/` private. It contains the demo password, hosting and stack configuration, device certificate, private key, CA, endpoint and telephone configuration. Also protect `.env*`, Wi-Fi secrets, firmware images and build artifacts. Never commit or paste them. Use the local sign-in pattern in `simulator/check_hardware.py`. Password location is **inside the repo**, not the parent workspace. Keep phone numbers, account identifiers and session details out of public artifacts.
