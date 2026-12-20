# Angithi Guardian

**What if nobody wakes up?** A real MQ-2 gas sensor on an ESP32 streams readings to AWS. When the demo is armed and the signal rises, the dashboard steps through Watch, Act and Call. With explicit real-call confirmation, AWS then phones the family one person at a time until someone presses 1. The prototype is uncalibrated and must never be used for life safety. Never produce CO, smoke or flame for a test.

[**Try the interactive demo**](https://demo.dizlyvz2hi0rf.amplifyapp.com/?demo=1) | [Watch the WinterHacks demo on YouTube](https://youtu.be/2RBTKclk8K0) | [Architecture diagram](docs/architecture/demo.png) | [Hosted dashboard (sign-in required)](https://demo.dizlyvz2hi0rf.amplifyapp.com/)

**For judges**

Open the interactive demo without signing in. Let the warning run for 18 seconds, then choose **Press 1 to answer**. Or wait eight more seconds to see the second contact ring. Restart and choose **I'm awake** during Act to stop escalation early.

The public demo runs in your browser with scripted data and fictional contacts. It cannot reach the device or make calls. The video shows the real Twilio call and the acknowledgement recorded by AWS. The separate live dashboard requires an authorized account.

[Submission writeup](docs/submission.md) | [Demo and call-chain runbook](docs/replay.md) | [Hardware build](docs/mq7.md) | [Test evidence](docs/test-results.md)

![Local rehearsal with fake calls: Rahul missed, Meera is ringing](docs/call-chain.png)

## What works

Hardware and real calls verified on 19 December 2026. The 20 December update adds a phone-free default and an explicit live-call confirmation. Details and timestamps are in [test evidence](docs/test-results.md).

| | Result |
|---|---|
| Live sensor | ESP32 and MQ-2 send raw readings over Wi-Fi and X.509 MQTT to AWS IoT Core, then Lambda, DynamoDB and the dashboard. The OLED shows each reading. |
| Real family calls | AWS calls each contact through Twilio. A Hindi and English message says it is a drill and asks for 1. Signed webhooks record the result. In two runs the first contact did not press 1, so the chain moved on and the second contact pressed 1. |
| Sensor-triggered run | A hand-sanitizer swab raised the MQ-2 from about 145 to 300–690 counts. In the armed run, Armed went to Watch, then Act, then Call in 11 seconds, and the call chain was answered on a real phone. |
| Safety guards | Arming expires after 10 minutes. The recorded loose-wire spikes triggered a 30-second pause. Calls are capped at 3 per run and 15 per day. **I'm awake** during Act cancels the calls. Phone numbers stay in an encrypted SSM parameter, never in the database or browser. |

## What is simulated

- The vent, fan, heater cut and room voice are dashboard animations. We dropped the physical servo window after the MG90S failed to move on the bench.
- Stages come from a rise in uncalibrated ADC counts above the baseline taken when armed. They are not CO concentrations.
- 112 is shown as the next step when nobody answers. It is never dialled.
- **Run the night** replays scripted readings. Choose **no calls** for rehearsal. Only the separately confirmed real-call option can dial phones.
- On the Twilio trial, every call starts with Twilio's announcement and can only reach verified numbers.

```mermaid
flowchart LR
  ESP[ESP32, MQ-2, OLED] -->|MQTT, X.509| IoT[AWS IoT Core]
  IoT -->|OLED alerts| ESP
  Replay[Replay Lambda] --> IoT
  IoT --> Rule[IoT Rule] --> Ingest[Lambda: ingest and stages] --> DB[(DynamoDB)]
  App[Amplify dashboard] -->|Cognito JWT| API[API Gateway]
  API --> Replay
  API --> Readers[History, answer and arm Lambdas] --> DB
  Ingest --> Chain[Family call chain]
  Replay --> Chain
  Chain -->|REST| Twilio[Twilio Voice]
  Twilio -->|signed webhooks: status and press 1| API
  SSM[(SSM SecureString)] -.-> Chain
```

## Try it

- **Hosted:** open the [Amplify dashboard](https://demo.dizlyvz2hi0rf.amplifyapp.com) with the demo login. Choose **Arm sensor · no calls** for live monitoring or stop the device, wait 30 seconds and choose **Run the night · no calls** for a scripted rehearsal. Use the [runbook](docs/replay.md) before a real-call test.
- **Local, no credentials:** `python -m simulator.local`, then in `web/` run `npm ci` and `npm run dev -- --mode mq7 --strictPort` with no AWS variables set. Calls are fake.
- **Checks:** `python -m pytest simulator backend/tests -q`, `python -m simulator.check_chain_ui`, and in `web/`, `npm run lint` and `npm run build -- --mode mq7`.

Use **firmware/mq7** and **backend/raw.yaml** for this build. The original concept below uses a separate firmware target, AWS stack and frontend mode.

<details>
<summary>Original full-device concept and team architecture</summary>

## Original full-device concept

The following describes the separate ZE07 design and its intended capabilities. The current build has none of its actuators: the window, fan, heater cut, siren and room voice exist only as dashboard simulation. Its calls use Twilio, not Amazon Connect. Costs and protections are unverified. Do not use the original stack or firmware for the MQ-7.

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
