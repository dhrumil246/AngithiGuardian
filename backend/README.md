# Backend (AWS SAM)

Room devices publish CO readings to AWS IoT Core. A Lambda records each reading, works out the room state, predicts time to danger and starts the escalation. Step Functions calls family one by one through Amazon Connect (Hindi, Polly) until someone acknowledges. The dashboard reads it all through an HTTP API that only accepts Cognito-signed-in users.

```
ESP32 ─MQTT─► IoT Core ─rule─► ingest Lambda ─► DynamoDB (readings, house, events)
   ▲                                │
   └── Device Shadow ◄── api / escalate / schedule Lambdas
                                    └─► Step Functions ─► Connect + Polly call / Telegram
Dashboard ─► HTTP API (Cognito JWT) ─► api Lambda
EventBridge Scheduler ─► schedule Lambda (offline check, 9 PM self-test, 7 AM report)
```

| File | Job |
|---|---|
| `template.yaml` | Every AWS resource |
| `src/common.py` | CO thresholds and prediction (mirrors `web/src/levels.ts`) |
| `src/ingest.py` | One telemetry message → reading, room state, escalation start |
| `src/api.py` | Dashboard routes |
| `src/escalate.py` | Step Functions tasks: call next person, check acknowledgement |
| `src/schedule.py` | Offline check, nightly self-test, morning report |
| `seed.py` | Demo house |

## Deploy

Needs the SAM CLI (`brew install aws-sam-cli`) and working AWS credentials (`aws configure`). Use one region for everything, e.g. `us-east-1` (Amazon Connect is there).

```bash
cd backend
sam build
sam deploy --guided   # stack name: angithi-guardian; leave Connect, Telegram and Vapid empty at first
```

For phone alerts, make a key pair once with `npx web-push generate-vapid-keys` and redeploy with `VapidPublicKey` and `VapidPrivateKey`. Each family member then taps "Turn on alerts on this phone" on the Alerts screen. On iPhone the app must be added to the Home Screen first.

Note the outputs: `ApiUrl`, `UserPoolId`, `UserPoolClientId`, `DevicePolicyName`, `HouseTableName`.

## Monitoring

The stack makes a CloudWatch dashboard (`DashboardUrl` in the outputs) showing CO by room, call chains, calls placed and not delivered, Lambda errors and device readings into IoT Core. It also sets alarms on every step from a reading to a phone call: each Lambda's errors, throttled readings, an IoT rule failure, a call chain that gave up, and a call nobody received. Deploy with `AlarmEmail` to get them by email (confirm the SNS email once). Lambdas and the state machine are traced in X-Ray.

## Seed the demo house

```bash
python seed.py <HouseTableName> sharma "+91XXXXXXXXXX" "+91XXXXXXXXXX"
```

## Add a family login

```bash
aws cognito-idp admin-create-user --user-pool-id <UserPoolId> --username you@example.com \
  --user-attributes Name=name,Value=Rahul Name=custom:house,Value=sharma Name=custom:member,Value=Rahul Name=custom:role,Value=admin
```

`custom:member` must match the member's name in the house (`Rahul`). Only an admin can set it, so nobody can act as another family member. `custom:role=admin` lets that person add rooms and turn a heater back on after an alarm.

## Register a room device

The easy way: the family admin opens **Add a room** in the dashboard. It registers the device and downloads its `secrets.h`, ready for `firmware/include/`.

By hand: thing name is `<houseId>-<roomId>`, e.g. `sharma-papa` (no dashes inside either id).

```bash
aws iot create-thing --thing-name sharma-papa
aws iot create-keys-and-certificate --set-as-active \
  --certificate-pem-outfile papa.cert.pem --private-key-outfile papa.private.key   # note certificateArn
aws iot attach-policy --policy-name <DevicePolicyName> --target <certificateArn>
aws iot attach-thing-principal --thing-name sharma-papa --principal <certificateArn>
aws iot describe-endpoint --endpoint-type iot:Data-ATS   # the MQTT host for the firmware
```

Never commit the `.pem` and `.key` files.

The device publishes to `ag/sharma-papa/telemetry` every 5 s:

```json
{"ppm": 41.5, "door": "closed", "angithi": "lit", "vent": "closed", "fan": false, "heater": true,
 "battery": 92, "rssi": -58, "awake": false, "fw": "1.3", "smoke": 3, "health": [...]}
```

Optional fields: `"status"` is `"warming"`, `"fault"` or `"test"` and overrides the room state unless CO reads Act or higher; `"tested": true` comes once after a self-test and stamps the room's last self-test time. `health` is the list the device health screen shows. The firmware is in `firmware/`.

It listens on its shadow for `desired.vent`, `desired.selftest` and `desired.announce` (another room is in danger: play the alert).

Test without hardware, from the IoT console's MQTT test client: publish the JSON above to `ag/sharma-papa/telemetry`, raising `ppm` to 80 and then 160.

## Phone calls (Amazon Connect)

1. Create a Connect instance in the same region and claim a phone number. Check outbound calls to India work; new instances may need a support case.
2. Redeploy with `ConnectInstanceId` first, so the stack links the `AnsweredFunctionName` Lambda to the instance.
3. Create a contact flow: **Set voice** (Kajal, Hindi, neural) → **Get customer input** with text-to-speech from the contact attribute `message`, waiting for 1 → on 1: **Invoke AWS Lambda function** (`AnsweredFunctionName` from the outputs) → **Play prompt** "धन्यवाद, कॉल रोक दी गई हैं" → **Disconnect**. On timeout: **Disconnect**.
4. Redeploy with `ConnectFlowId` (from the flow's ARN) and `ConnectSourcePhone`.

Pressing 1 counts like "I'm going to the room" in the app: the calls stop and the alerts inbox shows who answered.

Until then, and whenever a call fails, alerts go to Telegram: create a bot with @BotFather, send it a message, read your chat id from `https://api.telegram.org/bot<token>/getUpdates`, and redeploy with `TelegramToken` and `TelegramChatId`. With more than one house on the stack, give each house its own chat: set `telegramChatId` on its `meta` item, and that house's alerts go only there.

## Checks

```bash
python -m pytest tests
```

## Scheduled jobs

Offline check every 5 minutes, self-test at 9 PM, morning report at 7 AM and tonight's weather risk at 6 PM (all India time). The weather job reads the forecast for the house's `lat` and `lon` (set in `seed.py`) from [Open-Meteo](https://open-meteo.com/) and warns the family on cold, still nights.
