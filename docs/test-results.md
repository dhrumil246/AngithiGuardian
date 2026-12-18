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
