# Angithi Guardian

**What if nobody wakes up?** Angithi Guardian follows a simulated winter night from the first rising signal to a family member's response. The ESP32 sends raw MQ-2 readings over Wi-Fi to AWS and displays them on an OLED. A separate scripted replay demonstrates the family response. The prototype is uncalibrated and must never be used for life safety. Never produce CO for a test.

[Submission writeup](docs/submission.md) | [Hosted demo instructions](docs/replay.md) | [Build and teardown](docs/mq7.md) | [Test evidence](docs/test-results.md)

![A simulated call acknowledged by another browser during our AWS run](docs/answered.png)

## Try the dashboard

For live data, follow the [hardware runbook](docs/mq7.md). The active build uses the mq7 profile with the MQ-2 option. To run the scripted demo, stop the hardware publisher and wait at least 30 seconds.

Open the [Amplify dashboard](https://demo.dizlyvz2hi0rf.amplifyapp.com) with a demo login. Choose **Run the night**, then **Press 1 to answer** on a second signed-in screen during Call. Both views read the same persisted acknowledgement. The room, voice prompts and escalation are a simulation. No phone is dialled.

For a local run with no credentials, install requirements-demo.txt and run `python -m simulator.local`. In another terminal run `npm ci` and `npm run dev -- --mode mq7 --strictPort` from web/. Leave all AWS frontend variables unset for the local run.

```mermaid
flowchart LR
  MQTT[ESP32 or MQTT simulator] -->|X.509| IoT[AWS IoT Core]
  Replay[Authenticated replay Lambda] --> IoT
  IoT --> Rule[IoT Rule] --> Processor[Lambda] --> DB[(DynamoDB)]
  App[Amplify dashboard] -->|Cognito| API[API Gateway]
  API --> Replay
  API --> Readers[History and response Lambdas] --> DB
```

Use **firmware/mq7** and **backend/raw.yaml** for this profile. The original concept below uses a separate firmware target, AWS stack and frontend mode.

<details>
<summary>Original full-device concept and team architecture</summary>

## Original full-device concept

The following describes the separate ZE07 design and its intended capabilities. The cost, actuators, protection and calls below are unverified for the current build. Do not use the original stack or firmware for the MQ-7.

**A proposed bedside device for rooms heated with a coal angithi.**

Every winter in North India, families keep a coal angithi burning in a closed room to get through the night. Coal smoulders into carbon monoxide (CO), which has no smell or colour and puts people to sleep before it kills them. Each winter brings news of whole families found in the morning.

Angithi Guardian sits by the bed. When CO rises it opens the window, starts the fan, cuts the heater and wakes the room in Hindi, on its own, with or without Wi-Fi. If nobody responds, AWS wakes the rest of the house and phones the family, one person after another, until someone presses 1.

<p align="center">
  <img src="docs/overview.png" width="260" alt="The house overview: one card per room with its CO level and state">
  <img src="docs/emergency.png" width="260" alt="The emergency screen at 156 ppm: what the device already did and who is being called">
  <img src="docs/alerts.png" width="260" alt="The alerts inbox: each step of the night, from the first rise to the person who answered">
</p>

## What happens when gas rises

| CO in the room | The device, on its own | AWS, for the family |
|---|---|---|
| Door closed and angithi lit at bedtime | Plays a Hindi warning once | |
| **35 ppm**: watch | Amber light, says "open the window a little" | The dashboard predicts minutes to danger |
| **70 ppm**: act | Opens the window vent (a flap switch confirms it), fan on, heater cut, beeps and says "wake up, press the button" | Push alert to every family phone. If nobody presses "I'm awake" in 2 minutes, calls start |
| **150 ppm**: danger | Siren and "leave the room now" | Other rooms' devices announce it; family phones take over with the emergency screen; Amazon Connect calls away members, then the neighbour, in Hindi (Polly), until someone presses 1 |

Some choices make it safe to trust at night:

- **The device never waits for the cloud.** Losing Wi-Fi, AWS or power to the router changes nothing in the room.
- **Silence is never safe.** A device that stops reporting shows as offline, not safe. One that goes silent mid-alarm keeps its room in danger, and the family is told.
- **Nothing can quietly stop the calls.** Each step retries. If calling still fails, the family hears it on Telegram and push. Duplicate readings can't start two call chains, and a faulty device can't start one call after another.
- **Every night at 9 PM it tests itself:** vent, fan, relay, speaker and button, with each result on the phone. At 6 PM it checks the forecast and warns the house before a cold, still night.

## Built on AWS

```mermaid
flowchart LR
  D["ESP32 room device<br/>CO sensor, vent, fan,<br/>heater relay, Hindi voice"] -- "MQTT over TLS<br/>X.509 per device" --> IOT["AWS IoT Core"]
  IOT -- "IoT rule" --> ING["Lambda: ingest"]
  ING --> DDB[("DynamoDB<br/>readings, events, house")]
  ING -- "danger" --> SFN["Step Functions<br/>call escalation"]
  SFN --> ESC["Lambda: escalate"]
  ESC --> CON["Amazon Connect + Polly<br/>Hindi phone calls"]
  CON -- "press 1" --> ANS["Lambda: answered"]
  ESC -- "Device Shadow" --> IOT
  ING --> PUSH["Web Push to<br/>family phones"]
  WEB["Dashboard<br/>React, Amplify Hosting"] -- "Cognito JWT" --> API["API Gateway<br/>HTTP API"]
  API --> APIL["Lambda: api"]
  APIL --> DDB
  APIL -- "Device Shadow:<br/>vent, fan, self-test" --> IOT
  SCH["EventBridge Scheduler<br/>offline, 9 PM test,<br/>7 AM report, 6 PM weather"] --> SCHL["Lambda: schedules"]
  CW["CloudWatch<br/>alarms, dashboard, X-Ray"] -. watches .-> ING
  CW -.-> SFN
```

| Service | What it does here |
|---|---|
| AWS IoT Core | One certificate per device. The policy pins each device to its own topic and shadow. Device Shadow carries "open the vent", "run the fan", "self-test" and "another room is in danger" |
| AWS Lambda (Python, arm64) | Records each reading, works out the room state, predicts minutes to danger, places calls, serves the dashboard |
| AWS Step Functions | Calls family one by one: call, wait 2 minutes, check for an answer, next person. Up to 3 rounds while the room stays in danger. Retries, and a give-up path that still warns the family |
| Amazon Connect + Amazon Polly | Phone calls in Hindi (voice Kajal); pressing 1 stops the calls |
| Amazon DynamoDB | Readings (7-day expiry), the alerts inbox, and the house: rooms, members, call order |
| Amazon Cognito | Family logins. House, member and role are admin-set attributes nobody can change for themselves |
| Amazon API Gateway | The dashboard's HTTP API, behind a Cognito JWT authorizer |
| Amazon EventBridge Scheduler | Offline checks every 5 minutes, the 9 PM self-test, the 7 AM report and the 6 PM weather risk, on India time |
| Amazon CloudWatch + AWS X-Ray | Alarms on every step from a reading to a phone call, a dashboard with CO by room, and traces |
| AWS Amplify Hosting | Hosts the dashboard, which installs on a phone like an app and takes push alerts |

## In this repository

| Folder | What it is |
|---|---|
| [`firmware/`](firmware/README.md) | ESP32 firmware (PlatformIO): sensors, alarm logic, vent, voice, self-test, AWS IoT. Wiring table and setup |
| [`backend/`](backend/README.md) | AWS SAM stack: everything in the diagram. Deploy steps, Connect setup, device registration |
| [`web/`](web/) | Family dashboard: React, Vite and TypeScript. Sign-in, live rooms, emergency screen, alerts, device health, adding a room |
| [`amplify.yml`](amplify.yml) | Amplify Hosting build for the dashboard |

## Try it

The dashboard runs on a sample house with no setup:

```bash
cd web
npm install
npm run dev
```

Press **Run the agarbatti test** to watch a room climb from safe to danger, take over the screen and clear once the window opens.

To run it for real:

1. Deploy `backend/` with the SAM CLI ([steps](backend/README.md)).
2. Copy `web/.env.example` to `web/.env.local` and fill it from the stack outputs: `ApiUrl`, `UserPoolId` and `UserPoolClientId`.
3. Sign in as the family admin, open **Add a room**, and flash the downloaded `secrets.h` onto the device ([steps](firmware/README.md)).

To host the dashboard, connect the repo in the Amplify console (`amplify.yml` builds `web/`), add the three `VITE_` values as environment variables, and set the stack's `AllowedOrigin` to the Amplify URL.

## Checks

```bash
cd backend && python -m pytest tests          # CO logic, call chain, access rules, template
cd firmware && pio run                        # firmware build
cd firmware && c++ -std=c++17 -I src test/logic_test.cpp -o /tmp/logic_test && /tmp/logic_test
cd web && npm run build && npx oxlint
```

## How it was built

Built during WinterHacks 2026 (December 17–20) with [Claude Code](https://claude.com/claude-code) (Anthropic), an AI coding assistant. It was used for research, design, code across the firmware, backend and dashboard, and code review. Weather data by [Open-Meteo](https://open-meteo.com/).

## Licence

[MIT](LICENSE)

</details>
