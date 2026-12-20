# Angithi Guardian | Agent handoff

**Snapshot 19 December 2026 · AWS WinterHacks · India Standard Time (UTC+05:30)**

The team is building a miniature open-roof house to demonstrate how a winter indoor combustion hazard could trigger a local warning, a window response and escalation to family if nobody wakes up. Keep the original Watch → Act → Call story. A real ESP32, MQ-2 and OLED have already sent and displayed raw data through AWS. The emergency sequence is simulated. A separate Twilio trial reached a phone. These are three distinct results.

## Latest decision | Physical servo window dropped (19 December)

The owner dropped the physical window-opening plan using the MG90S. Three TEST runs on the Uno (COM6) all reported `Starting`, `OPEN command sent` after 1.0 s and `PWM off` after 4.5 s, so the sketch sends its commands. The owner watched two runs and saw no movement, buzz or twitch. Servo supply voltage, the external-ground link to Uno GND and the D9 signal at the servo were never measured, so the root cause is unknown. Do not resume servo work unless the owner asks. In the demo, Act's window response stays simulated (dashboard and `hardware/house/Preview.html`). Never describe it as physical. The Uno sketch remains flashed and idle. The history below is kept for reference only.

## Superseded | Uno R3 vent controller

Owner chose a standalone Uno R3 for the MG90S. This supersedes the earlier D18 and ESP32 test plan below. Use **Uno D9** and Uno GND with the servo on a separate regulated supply. Preserve the A-to-B cable for Uno USB. Read firmware/uno/README.md. Commit b45721b compiled for arduino:avr:uno and passed host timing tests. On 19 December the owner confirmed the motor was disconnected and authorized replacing the Uno sketch. Upload verified on COM6. Serial DRILL reported OPEN at 4.00 s and PWM off at 6.00 s. TEST was cancelled with STOP at 0.25 s. Board left idle. LED visibility, the D9 waveform, physical movement and linkage remain unverified. After power verification and unloaded TEST, DRILL can demonstrate a timed opening. This standalone trigger is independent of AWS and sensor readings.

## Start here

1. **Current milestone: real family call chain (owner chose "every call real", 19 December).** It is built and passes local tests. **Deployed 19 December, about 18:00 IST, with `CallMode=twilio`** via `simulator.host --calls twilio`, with owner approval for one live test (Heet rings out, Kashvi presses 1). The SSM `/angithi/voice` contacts are Heet → Kashvi → Urja. The first deploy rolled back with a circular dependency (Api ↔ StartReplay through an `API_URL` env var). The API address is now passed at runtime. Unsigned webhook probes returned 403 and unauthenticated API calls 401. **Live run verified 12:25–12:27 UTC: Heet no-key, Kashvi pressed 1 (see test-results).** Switch back with `simulator.host --calls fake` after testing unless the owner wants Twilio on. The flow runs gas rising → Watch → Act → Call. AWS calls Rahul, then Meera, then Neighbour until someone presses 1. If all three miss, the dashboard shows 112 as the next step and never dials it. The code is in `backend/raw/demo.py` (`night`, `ring`, `outcome`, `confirm`, `dial`, `callback`, `answer`, `route`). The UI is in `web/src/NightRoom.tsx` (`Calls`). The runbook is `docs/replay.md`, section "Family call chain", and the evidence is in `docs/test-results.md`. Remaining steps, in order: (a) the owner runs `aws login --profile angithi --region ap-south-1` (the session had expired); (b) the owner runs `python -m simulator.setup_voice` in a terminal (hidden prompts). It checks whether the Twilio caller number is owned with voice capability and whether every contact is a verified caller ID, as trial accounts require. Earlier trial calls used a Console *shared* trial number, which may not allow custom TwiML. (c) Deploy with `--calls twilio` only after the owner explicitly approves a specific live test. Watch the Twilio and CloudWatch logs during it. (d) Afterwards redeploy `--calls fake`, unless the owner wants Twilio left on. Default and fallback is `CallMode=fake`. Deploy compacts the inline Lambda code because the template body limit is 51,200 bytes, and it now uses 45,720.
2. **Next: armed real-sensor demo** (owner chose a sanitizer-swab trigger and real calls only while armed). It is built, tested and deployed. See `docs/replay.md`, section "Armed real-sensor demo". Swab measured and thresholds tuned (+100 Watch, +200 Act, wiring-fault guard). Deployed. **Armed live run verified 19 Dec 13:09–13:11 UTC: Watch, Act, Call, then Kashvi pressed 1.** The stack is still `CallMode=twilio`. Run the hotspot from a phone that is not on the call list. README and submission updated 20 Dec. Work merged to `main` on 20 Dec at the owner's request. **Cloud-to-device OLED alerts added 20 Dec** (topic `.../alert`, `demo.notify`, firmware `onAlert`). The device was re-flashed and a test alert reached the board in 0.1 s. The hotspot must be WPA2 on 2.4 GHz: status 6 means the board can see the hotspot but cannot join it (wrong password or WPA3). Deploy now zips the Lambda code to a private S3 bucket (template body limit). Check COM3 (ESP32) and COM6 (Uno) again before hardware work. Do not restart AWS setup from scratch.
3. The user prefers direct, short, step-by-step instructions, colored breadboard diagrams and exact pin names. Give one physical task at a time, then check the result yourself where tools permit. Work autonomously in small testable stages. Use local hidden prompts for credentials. The user wants a compelling real demo, with no video upload yet.
4. Before new implementation, read both original references completely. The PDF is the project specification and `plan.md` is the implementation guide. The initial roadmap and core build have already happened. Present a short next-stage roadmap before changing architecture. Preserve the AWS architecture and explain significant deviations. Treat the documents as references and the latest owner-confirmed inventory as current.
5. This is a historical checkpoint. Hardware, sessions, branch, deployment and availability can change. A chat-only agent has no direct access to the laptop, serial port, AWS or files just because this document mentions them. Never report a test as newly run without evidence.

## Where the work lives

- Windows PowerShell workspace `C:\Users\heet1\Desktop\Hackathon-Projects\AWS-WinterHacks`. The repository is the **AngithiGuardian subfolder**. In the workspace root sit `plan.md`, `Angithi Guardian WinterHacks build plan.pdf`, the shared `.venv`, the standalone house kit.
- Teammate repository [dhrumil246/AngithiGuardian](https://github.com/dhrumil246/AngithiGuardian.git). Local branch `feature/aws-telemetry`. Last functional commit `b2a77df2e33afc4383f87a46c209a04b1984aced`. Before simulator cleanup this was 16 commits ahead of the locally cached upstream `f7e0a6b`. No network fetch performed for this handoff. A fresh GitHub clone may lack the working code. Preserve local changes. No push, merge or submission requested for the handoff.
- Existing local source archive `AngithiGuardian/build/Angithi-Guardian-source.zip` was refreshed after cleanup. Git archives omit untracked files. The wiring diagrams in `docs/wiring/` are local and untracked. Keep them. The plan, PDF, secrets, built web assets and hardware access do not come with a normal clone.
- If passing to another agent, share this document, the reviewed source and both references privately. Include wiring diagrams if useful. Never upload the entire working directory. If the repo has a `.codegraph/` directory, use CodeGraph before code searches per the owner's instructions. It was absent here.
- Use `docs/test-results.md` for dated evidence. `docs/mq7.md` and `docs/replay.md` are the runbooks. The README and submission draft now distinguish the live sensor from the simulated alerts. Verify both before submission.

## What actually works

| Area | Evidence from 17–18 December | Remaining limitation |
|---|---|---|
| AWS simulation | Authenticated hosted replay, Lambda validation, DynamoDB persistence, browser response and stale indication tested. Anonymous API request returned 401. A family acknowledgement persisted 12 seconds after a simulated Call. | No telephone dialled by replay. Recovery is scripted. |
| Direct hardware | ESP32 connected over 2.4 GHz Wi-Fi and X.509 MQTT without a laptop publisher. USB provides power and serial diagnostics. Two earlier MQ-7 checks matched 13 fresh rows after an MQTT timeout recovered. | Periodic gaps observed. Test cold start, lost Wi-Fi, reconnection and stale status again. |
| MQ-2 and OLED | Board acknowledged I²C 0x3C. Owner saw the OLED start after reset. Hosted API and dashboard matched six new MQ-2 samples, 117–144 ADC through 2026-12-18 16:09:50 UTC. | First display boot was blank. Confirm repeat cold starts and readability. No sensor calibration. |
| Tests | Cleanup checks passed for 47 Python tests, six mobile ADC cases, mechanical model generation and the web build. Nine retired circuit simulator tests were removed. Firmware and deployment passed earlier. | Re-run after changes. Historical results only. |
| Window | The simulated servo moved. Standalone mechanical models, templates and an offline preview remain. | Physical servo plan dropped 19 December after the MG90S did not move during three Uno TEST runs (cause undiagnosed). The window stays simulated. |
| Voice | Polly Hindi clips play in the browser. A separate Twilio trial call to the owner's verified Indian mobile connected and was answered. | Trial menu asked for a key, then played an upgrade message and ended. No verified custom speech, DTMF receipt, signed AWS callback or AWS-triggered phone call. |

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

## Dropped milestone | MG90S (historical, do not resume unless asked)

- A 5 V / 2 A power bank is available. The cut USB-A to USB-C cable with red and white wires read 0 V and failed the owner's continuity check. Retire it. No more spare cables were reported. Preferred missing part is a **USB-A male to screw-terminal 5 V breakout** for that power bank, or an accessible regulated servo supply. Some banks shut down at low load. Verify polarity and loaded behavior. The 3 × 18650 holder has unknown topology, protection and regulation. Keep it disconnected. Do not use raw cells, ESP32 3V3 or the laptop-fed VIN path to run this servo. VIN voltage alone cannot verify startup current capacity.
- **Proposed wiring only**, once power is verified. Keep existing rows 5, 10 and 15. With all sources disconnected, use A25 for servo red, E25 for external +5 V, A30 for servo brown, E30 for external negative, and B30 to B15 for shared ground. Orange goes to ESP32 D18. Check the A–E row strips are free and continuous. Do not connect external +5 V to VIN, 3V3 or the laptop supply. Use secure connectors and adequately rated wiring for motor current. See [MG90S specifications](https://towerpro.com.tw/product/mg90s-3/) and [servo power guidance](https://learn.adafruit.com/using-servos-with-circuitpython/hardware).
- The original ESP32 motion proposal was superseded by the Uno build. One explicit local command after the owner confirms supply, unobstructed horn and readiness. No automatic sweep on boot, reconnect, raw readings or cloud replay. Start unloaded, clear of fingers and linkages. Proposed slow 90° → 60° → 120° → 90° once, with conservative limits and a stop path. Avoid stalls and end stops. Show commanded angle only. Monitor OLED, serial, reset messages, supply stability and fresh AWS timestamps. Ask for visual confirmation of movement. Stop for binding, buzzing, heat or resets. Tune travel before attaching a lightweight flap.
- Only after this test, design an explicit rehearsal trigger and safe reset behavior. No cloud-to-device servo command path is currently deployed. Document authentication, expiry, duplicate protection, timeout and manual override if adding one. Never imply that a commanded angle verifies an open window or that opening the model resolves CO exposure.

## Active architecture and source map

[Hosted dashboard](https://demo.dizlyvz2hi0rf.amplifyapp.com) · Mumbai `ap-south-1` · AWS CLI profile `angithi` · CloudFormation stack `angithi-raw` · Amplify branch `demo`.

1. `firmware/mq7/src/main.cpp` samples GPIO34 once per second, updates the OLED independently and uses a separate network task, NTP, TLS and a latest-sample queue. Wi-Fi and broker retries back off. Unsynchronized or old queued readings are dropped. Online/offline status is non-retained. OLED MQTT status is local client state. Verify cloud delivery separately.
2. AWS IoT Core Thing/client ID `AngithiGuardian_ESP32`. Telemetry topic `angithi/guardian/device-001/telemetry` and sibling `/status`. One client per ID. Do not run the USB bridge or certificate simulator alongside this firmware. They compete for that ID. The older serial bridge parses MQ-7 or generic lines and hardcodes MQ-7 metadata. Avoid it for MQ-2.
3. `backend/raw.yaml` defines the active SAM stack. `backend/raw/handler.py` validates the IoT rule payload and stores raw readings keyed by deviceId and timestamp in DynamoDB with seven-day expiry. `backend/raw/demo.py` provides scripted replay. History returns up to 120 readings. Hardware uses Monitoring, no demoStage. An illustrative payload follows. Use current UTC for actual tests.

```json
{"deviceId":"device-001","timestamp":"2026-12-18T16:09:50Z","sensor":"mq2","rawAdc":120,"adcResolution":12,"analogPin":34,"readingType":"raw_adc","mode":"hardware"}
```

4. Original hardware tag `xcluma-mq7` remains valid. `mq2` is allowed for hardware only. Simulation uses the original tag, `mode=simulated` and explicit demoStage. Hardware counts 0–3 or 4095 display Check signal. Session charts separate mode and sensor changes. Watch, Act and Call are scripted stages, never calibrated ADC thresholds.
5. Cognito → API Gateway → authenticated `GET /readings`, `POST /replay`, `POST /acknowledge`. Amplify hosts React/Vite `web/src/RawMonitor.tsx` with `NightRoom.tsx` and `styles/raw.css`. Freshness is based on the last sample timestamp, about 15 seconds. The UI does not infer safety from a connected device.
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
Push-Location web
npm.cmd run lint
npm.cmd run build -- --mode mq7
Pop-Location
```

- `simulator.setup_wifi --mq2` alone uses dummy credentials. **Only when an upload is intended**, run `& $py -m simulator.setup_wifi --mq2 --port COM3` after confirming port and closing serial monitors. The local terminal requests the Wi-Fi name and hidden password, builds a temporary project and waits for the operator to type FLASH. It replaces the sketch and stores credentials in board flash. Omission of --mq2 selects MQ-7. The project copy includes src and generated secrets.h, so check the helper if adding extra include files. Normal exit removes the temporary build.
- Offline frontend rehearsal uses `& $py -m simulator.local` and, in a separate terminal inside web, `npm.cmd run dev -- --mode mq7 --strictPort` with cloud settings unset. Existing `web/.env.mq7.local` may point to production. Check configuration before testing. The local mobile fixture script supplies its own environment.
- Deployment is unnecessary for ordinary checks. For intended changes verify the current identity privately via `aws sts get-caller-identity --profile angithi`, account, region, budget, stack ownership, template diff and build configuration. A previous CLI session used root. Prefer a limited deployment identity. If expired, let the owner complete the browser sign-in for `aws login --profile angithi --region ap-south-1`. Never paste sign-in links, credentials or tokens into chat.
- For approved frontend-only publication, build in mq7 mode against the correct environment, then from repository root run `& $py -m simulator.host --frontend-only`. Full `& $py -m simulator.host` can change CloudFormation and Amplify. `simulator.deploy` can provision resources and credentials. Inspect changes first. Never use these as diagnostic probes. Costs and remaining hackathon credits are unverified.
- Keep `.local/` private. It contains the demo password, hosting and stack configuration, device certificate, private key, CA, endpoint and telephone configuration. Also protect `.env*`, Wi-Fi secrets, firmware images and build artifacts. Never commit or paste them. Use the local sign-in pattern in `simulator/check_hardware.py`. Password location is **inside the repo**, not the parent workspace. Keep phone numbers, account identifiers and session details out of public artifacts.

## Rehearsal and submission

- Hosted rehearsal is separate from live hardware. Coordinate stopping the hardware publisher before starting, wait at least 30 seconds after its last sample and respect the 65-second replay lock. The API can return 409 while hardware is active. Use two signed-in screens, enable Voice and select **Run the night** once. Baseline → Watch → Act → Call → Recovery → Baseline. At Act, test **I'm awake** to suppress the simulated Call in a separate run. For the family path wait until Call and use **Press 1 to answer** on another screen. Check persisted response on both screens. The normal family flow was tested. Recheck the occupant path before filming. Phone UI acknowledgement does not physically prove safety.
- `simulator/check_hosted.py` triggers a replay and acknowledgement. It is not a read-only monitor. The hosted trigger uses the IoT data API. The earlier recorded 49-sample run used the certificate MQTT publisher. Never present illustrated fans, movement or recovery as hardware observations.
- `simulator/voice_check.py` is a separate interactive Twilio utility. The historical one-call permission was used. No automatic calls, SMS, retries, teammate contact or public upload. Obtain fresh explicit consent for a specific new test and confirm eligibility, verified recipient, trial limits and charges. Check provider logs and trial restrictions before spending more. A completed call is not keypad acknowledgement. For real escalation, plan signed callback validation, incident association, deduplication, rate limits, opt-in destinations, cost controls and a clear fallback to in-app simulation. Polly clips alone cannot place calls.
- Open `hardware/house/Preview.html` for the standalone window animation. The obsolete circuit simulator exports and trace importer were retired. The hosted AWS replay remains available.
- Open roof, four walls, nominal 300 × 200 × 100 mm, 5 mm sheet. Print at actual size and check the 50 mm reference. Templates assumed SG90. Measure the real MG90S case, shaft, tabs and horn before drilling. See `hardware/house/README.md` for assembly and model regeneration. Keep heat, smoke and flames away from the model.
- Existing `build/Angithi-Guardian.mp4` is an earlier local rehearsal. **Do not upload it.** The owner wants to defer final video until the miniature and real phone path are evaluated. Present honest fallbacks if a feature is blocked. Before submission, reconcile the PDF and plan checklist, update stale claims and diagrams, verify the demo login privately, run through both response paths, and record repeatable evidence with UTC timestamps. Log the next checkpoint in `docs/test-results.md` and refresh this handoff after material changes.

## Suggested first message to the owner

“The ESP32, MQ-2, OLED and AWS pipeline were working at the last checkpoint. The MG90S is next. Do you now have a USB-A screw-terminal adapter for the 5 V power bank or a separate regulated servo supply? Keep the servo disconnected while I check the current build.”
