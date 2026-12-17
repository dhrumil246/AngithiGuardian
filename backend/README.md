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
sam deploy --guided   # stack name: angithi-guardian; leave Connect and Telegram empty at first
```

Note the outputs: `ApiUrl`, `UserPoolId`, `UserPoolClientId`, `DevicePolicyName`, `HouseTableName`.

## Seed the demo house

```bash
python seed.py <HouseTableName> sharma "+91XXXXXXXXXX" "+91XXXXXXXXXX"
```

## Add a family login

```bash
aws cognito-idp admin-create-user --user-pool-id <UserPoolId> --username you@example.com \
  --user-attributes Name=name,Value=Rahul Name=custom:house,Value=sharma Name=custom:member,Value=Rahul Name=custom:role,Value=admin
```

`custom:member` must match the member's name in the house (`Rahul`). Only an admin can set it, so nobody can act as another family member.

## Register a room device

Thing name is `<houseId>-<roomId>`, e.g. `sharma-papa`.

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
2. Create a contact flow: **Set voice** (Kajal, Hindi, neural) → **Play prompt** with text-to-speech from the contact attribute `message` → **Get customer input** (press 1) → **Disconnect**.
3. Redeploy with `ConnectInstanceId`, `ConnectFlowId` (from the flow's ARN) and `ConnectSourcePhone`.

Until then, and whenever a call fails, alerts go to Telegram: create a bot with @BotFather, send it a message, read your chat id from `https://api.telegram.org/bot<token>/getUpdates`, and redeploy with `TelegramToken` and `TelegramChatId`.

## Checks

```bash
python -m pytest tests
```

Not built yet: Web Push alerts, the evening weather-risk job, and the admin-only "heater back on" route.
