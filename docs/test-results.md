# Verification checklist

- [x] Simulator and contract
- [x] Processor and storage
- [x] Infrastructure validation
- [x] Dashboard and local replay
- [x] Firmware compilation
- [x] Live AWS round trip
- [x] ESP32 serial and USB bridge to the hosted dashboard
- [x] Direct ESP32 Wi-Fi/MQTT test

## 17 December 2026 · Windows

- Python 3.12 passed 21 MQ-7 tests and 15 existing backend tests. Moto emulated DynamoDB. These tests bypass the network and IoT broker.
- cfn-lint passed for ap-south-1. CloudFormation successfully deployed and updated the angithi-raw stack in Mumbai.
- npm production builds passed for both default and mq7 modes. Oxlint passed. Chromium at 390 px showed simulated Baseline, Watch, Act and Call. At 1280 px it showed No recent signal after publishing stopped.
- PlatformIO esp32dev built both serial-only and network-enabled images using placeholder secrets. Sensor calibration, heater operation, Wi-Fi recovery and TLS on the board are unverified.
- A subsequent physical test used the existing Arduino sketch on COM3 at 115200 baud. The USB bridge published 13 ADC samples, range 909–928. The authenticated Amplify dashboard matched the final sample of 916 at 17:40:53 UTC in hardware / Monitoring mode. No firmware was flashed. The operator later reported AO on D2 and DO on D15. The previous bridge assigned GPIO 34 without verifying the running sketch or physical pin. Treat those 13 samples as evidence of transport only. Sensor origin is unverified.
- Published five MQTT samples via mutual TLS and verified their arrival in DynamoDB. The authenticated API and browser matched the 1842 sample at 17:29:28 UTC on Amplify. An anonymous request returned HTTP 401.
- The filmed 49-sample run showed Watch, Act, Call, Recovery and Baseline. A separate mobile viewport answered the simulated Call at 17:30:54 UTC. DynamoDB stored the acknowledgement on the 17:30:42 UTC item. The browser flagged stale data after the run stopped.
- The signed-in hosted replay control returned HTTP 202. A 390 px browser acknowledged a second Call at 17:35:27 UTC, then observed Recovery and Baseline. The two 49-sample runs and six individual samples accounted for 104 rows.
- The demo export is 109.58 seconds with H.264 video and AAC audio. FFmpeg decoded it without errors. The Hindi prompts are Amazon Polly clips. No SMS, outbound calls, real gas or physical room actions were tested.

## 18 December 2026 · Twilio trial

- [x] The operator ran the standalone Voice test from a US Twilio number to their Indian mobile. The supplied terminal output showed queued, in-progress and completed. This confirms an answered connection and normal termination.
- [x] The operator personally answered and heard the Twilio trial announcement.
- [ ] Confirm playback after the announcement. The first call used Twilio's sample text-to-speech template.
- [x] The operator heard the trial keypad menu, pressed 1, heard an upgrade prompt and the call ended. The Twilio sample had no AWS callback.
- [ ] Independently verify digit receipt, validate a signed callback and link it to an AWS incident. Keep call completion separate from family acknowledgement.
- [ ] Verify custom Hindi playback and an AWS-triggered call. Neither was part of the standalone test.

## 18 December 2026 | GPIO34 and Amplify

- The USB bridge discarded queued serial data and accepted fresh samples at the one-second sketch cadence. A separate laptop MQTT reconnect test received a broker acknowledgement after an interrupted connection.
- Amplify frontend deployment succeeded. From 15:35:28 through 15:35:39 UTC, all eight hardware samples from two USB bridge sessions matched the authenticated history. The mobile dashboard showed the lower-limit warning on both sessions.
- All eight values were zero. The reported divider output was 80 mV. These observations establish transport and display behavior only. The MQ-7 response and CO concentration remain unverified.
- Mobile fixtures covered hardware counts 0, 3, 4, 1300 and 4095 plus simulated zero. The hardware warning covers counts 0 through 3 and 4095. The lower band reflects observed bench noise during a Wi-Fi outage, without inferring a CO level.
- Direct Wi-Fi passed after local configuration and operator-confirmed upload. An initial MQTT timeout recovered automatically. With the USB publisher stopped, two observer runs matched six and seven new samples respectively through 15:45:00 and 15:45:29 UTC. Both runs reported raw ADC 0. The second screenshot showed Connected and Check signal together. This test used a powered ESP32 and no laptop MQTT publisher.
- The firmware sends non-retained online and offline events because the deployment allows ordinary publishes only. AWS permissions remained unchanged.

## 18 December 2026 | OLED and MQ-2

- The operator confirmed the OLED lit after a board reset. Startup reported I2C address 0x3C with the SSD1306 128x64 driver. Initial blank output means unattended cold startup still needs checking.
- After reset, the hosted monitor verified six fresh MQ-2 readings through 16:09:50 UTC in the range 117 to 144. Earlier samples included gaps. This checks connectivity and sensor labeling only.
- The dashboard starts a new chart when sensor type changes. New MQ-2 hardware data uses sensor mq2. The simulated workflow retains the original MQ-7 contract.

## 19 December 2026 | Uno R3 and MG90S servo

- Uno on COM6 at 115200 baud ran the VentDemo sketch. Three TEST commands each logged the startup banner, then `Starting`, `OPEN command sent` 1.0 s later and `PWM off` 4.5 s after the command. This matches the programmed timing. The pulse output was not measured with a meter or scope.
- Wiring reported by the operator: servo orange to D9, ground to ground, servo red to a separate external 5 V supply. The operator watched two runs and saw no movement, buzz or twitch. Servo supply voltage, whether the external supply negative reached Uno GND, and the D9 signal at the servo were never measured. The fault was not identified.
- The owner dropped the physical window-opening plan. The window response remains simulated only.

## 19 December 2026 | Family call chain (local only)

- Added the family call chain to the replay worker (`backend/raw/demo.py`). Nine new tests on a virtual clock cover: `off` keeping the fixed stage, fake mode with nobody answering, an in-app answer by the second contact, occupant suppression, signed Twilio callbacks with a wrong-signature rejection, answered without pressing 1, the daily limit, the watchdog and stage cap, and webhooks refused outside Twilio mode. The full suite passed with 56 tests. Twilio was replaced by a recorder, so these tests show the logic, not phone delivery.
- `simulator.check_chain_ui` ran two local nights in Chromium against the emulator, with fake calls. Night 1 passed: Rahul missed, Meera answered in the app, Family acknowledged. Night 2 passed at 390 px: all three missed, 112 shown as not dialled, no horizontal overflow. Screenshots are in `build/chain-*.png`.
- cfn-lint passed for the SAM template and for the deploy-transformed template. The inline template body is 45,720 bytes against the 51,200-byte limit. Oxlint and the mq7 production build passed.
- Not yet done: AWS deployment (the CLI session had expired), Twilio configuration, and any real call. No phone was dialled.
- Deployed with `CallMode=twilio` (owner approved one live test). The first update rolled back: an `API_URL` environment reference made a circular dependency between the API and the replay function that cfn-lint did not report. Fixed by passing the API address at runtime. A local SAM transform cycle check reproduced the old cycle and found none in the fix. Live probes: unsigned `/voice/status` and `/voice/gather` returned 403 after reading the SSM settings, and `/voice/answer` and `/readings` without a token returned 401. No call placed by these checks.
- **Live Twilio chain run, 19 December 2026 (owner approved).** Incident 12:25:53 UTC, CallMode twilio. Heet's call ended without the 1 key (`no-key`, 12:26:40 UTC). The chain moved to Kashvi, who pressed 1 on the call at 12:27:06 UTC (`ackVia=phone`). The stored stages were Baseline, Watch, Act, Call, Recovery, Baseline. The daily counter showed 2 calls. The owner reported that both calls arrived and the dashboard matched. This was a scripted (simulated) sensor run with real phone calls, not a hardware-triggered incident.

## 19 December 2026 | Armed real-sensor demo (built, awaiting the sensor)

- Seven new tests (`simulator/test_sensor_demo.py`). Unarmed hardware stays Monitoring even at a large rise. Arming needs at least five live readings and uses their median. Disarm and expiry both return to Monitoring. A rise runs Armed, Watch, Act, Call, Recovery, Armed. Call holds while a contact is ringing. I'm awake during Act prevents Call. Fake rings time out on device samples. Re-arming is refused during an incident. The tests caught simulated Call rows entering the hardware branch, now fixed. Full suite: 63 passed.
- Chromium at 390 px rendered mocked armed hardware rows: Armed with the disarm countdown, and Call with the Twilio chain and the real-sensor disclaimer. No horizontal overflow.
- Deployed (CallMode twilio, code from the private S3 zip). Live probes: `/arm` and `/voice/answer` without a token returned 401, and the unsigned webhook returned 403. The thresholds (+60 Watch, +150 Act) are placeholders until the MQ-2 swab response is measured. No hardware-triggered run yet.
- **MQ-2 swab measurement, 19 December 2026, 12:54–13:04 UTC** (readings recorded from DynamoDB). Settled baseline was 140–150 counts with about ±15 noise. A hand-sanitizer swab held near the sensor (about 13:01:50–13:03:20) raised the signal to 300–690 within 2 s, and it held for about 90 s. It fell back to about 260 within 30 s, then to about 175. Twice a loose ground produced one-second jumps to about 2830, then 0 (12:56:32 and 12:59:32). The tuned thresholds are +100 Watch and +200 Act. The new fault rule (≥ 2500, ≤ 40, or a step ≥ 800) blocks escalation for 30 s. Two tests replay the recorded spike and swab sequences: 65 passed. Redeployed and fresh readings confirmed, with no Processor errors. No armed run yet.
- **Armed real-sensor run with real calls, 19 December 2026** (owner-run, verified from DynamoDB on 20 December). The hardware stages were Watch at 13:09:49 UTC (361 counts), Act at 13:09:50 (497), and Call at 13:10:00 (572), exactly after the 10 s Act window. Twilio chain: Heet `no-key` at 13:10:48, then Kashvi pressed 1 on the phone at 13:11:13 (`ackVia=phone`). No fault rows. The stage returned to Armed at 13:13:56 with no Recovery samples, consistent with the hotspot dropping during a call (a gap of more than 15 s restarts the stage). Daily counter: 4 calls on 19 December. Lesson: the hotspot phone should not be on the call list, or should have VoLTE or Wi-Fi Calling, because a voice call can cut its data.

## 20 December 2026 | Cloud-to-device OLED alerts

- The firmware subscribes to `angithi/guardian/device-001/alert` and shows the title (top 16 rows), the detail and the live reading. The screen blinks during Act and Call. The backend publishes on armed stage changes, each contact called, a press of 1, I'm awake, nobody answering, and a wiring fault. Two new tests check the sequence and the compact JSON the firmware parses. Suite: 67 passed. Both PlatformIO builds passed (serial-only, and network with dummy credentials).
- Deployed. The device policy was updated in place (same name, version 2, still attached) to allow Subscribe and Receive on that one topic only. The owner re-flashed with `setup_wifi --mq2`. The first attempt stayed at Wi-Fi status 6 until the hotspot settings and password were corrected.
- End-to-end check over serial: the board logged `MQTT connected, alerts subscribed` 7.0 s after reset. A test alert published from AWS at 10.9 s was logged as `Alert: HELLO | Test from AWS` at 11.0 s. No calls were involved. A full armed run with the OLED has not been done yet.

## 20 December 2026 | Explicit call confirmation and cancellation

- 77 Python tests passed. Local browser checks covered six ADC cases, the simulated chain with an app answer and with all three contacts missing, and stubbed mobile confirmation and dismissal. Frontend lint, production build and template lint passed.
- Published the raw stack and Amplify dashboard with Twilio available. Default rehearsal requests send `fake`. A live request requires `confirm-real-calls` and Twilio configuration. One session can start one chain. Stop invalidates the session and attempts provider cancellation. Live hang-up was not tested.
- The ESP32 logged the MQTT alert and the owner confirmed both “OLED TEST” and “AWS link check” were visible. Five fresh MQ-2 readings matched the hosted dashboard through 04:28:45 UTC, range 125–133.
- At 04:26:49 UTC the stored sequence was 112, 112, 2833, 122, 119. The isolated spike falls in the fault range. Its cause is unknown. Check breadboard and ground continuity with power disconnected before the demo.
- A mobile browser on the hosted app allowed only `fake` and `off` writes to /arm during the check. Both returned 200. The dashboard showed Armed with baseline 145, then Monitoring and idle after cancellation. The DynamoDB call budget read zero before and after. This check did not exercise a live phone call or a full armed escalation.
- The deployed CloudFormation template and Lambda package key matched the local build. The local two-screen recorder walkthrough reached acknowledgement, Recovery, Baseline and offline with recording disabled and shorter title cards. The hosted recorder was left unrun while hardware was active.

## 20 December 2026 | Filmed phone drill

- Three separately authorized single-recipient drills used scripted telemetry and real Twilio calls. The first logged no keypress. The next two recorded phone acknowledgements.
- The filmed Call stage began at 06:11:10 UTC. The DynamoDB incident recorded `callState=acknowledged` and `ackVia=phone` at 06:11:54 UTC. The 44 seconds measure time from the Call stage to acknowledgement.
- [Public demonstration](https://youtu.be/2RBTKclk8K0). The phone number is masked. The family response proves a keypress only.
