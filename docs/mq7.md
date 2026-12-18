# Angithi Guardian · MQ-7 prototype

This profile monitors signal changes near an angithi. An ESP32 or simulator sends raw samples through AWS IoT Core → IoT Rule → Python Lambda → DynamoDB → history Lambda → Cognito-protected API Gateway → React on Amplify. It reuses the family dashboard's sign-in, styles and hosting setup. Deploy raw.yaml separately so a demo cannot enter the full-device ppm escalation path. No calls, messages, predictions, Shadow commands or physical actions are enabled.

For the deployed workflow see [the hosted replay guide](replay.md). The manual SAM workflow below is an alternative for a fresh stack.

## Run locally

Use Python 3.12 and Node 24. From the repository root in PowerShell, with a virtual environment active, run

```powershell
python -m pip install -r requirements-demo.txt
python -m pytest simulator backend/tests -q
python -m simulator.local
```

In a second terminal, leave the three AWS variables in web/.env.local unset for this run.

```powershell
Set-Location web
npm ci
npm run dev -- --mode mq7 --strictPort
```

Open http://localhost:5173 using that exact hostname. Choose Run the night for the complete 49-sample sequence with a shared simulated acknowledgement and recovery. Choose Baseline for five samples, Rising for yellow Watch, or Critical for the entire 18-second sequence through orange Act and red Call. Replay Baseline to return. The local server advances on reads, emulates the rule envelope and DynamoDB in memory, and runs the same handlers. Closing it clears history. It skips MQTT, IAM and Cognito. Only the development server can use this fallback. For browser verification install Playwright with `python -m pip install playwright`, run `python -m playwright install chromium`, then `python simulator/check_ui.py` at the root.

## Deploy to Mumbai

Use a separate demo stack in ap-south-1. Charges may apply. In Billing and Cost Management → Budgets → Create budget, choose a monthly cost budget and set your own amount and alert email. Check Cost Explorer during testing. Use AWS CLI and SAM CLI with an authorized account. Check the account before deploying. From the root run

```powershell
aws sts get-caller-identity
Set-Location backend
sam build --template-file raw.yaml
sam deploy --template-file .aws-sam/build/template.yaml --stack-name angithi-raw --region ap-south-1 --resolve-s3 --capabilities CAPABILITY_IAM --confirm-changeset
Set-Location ..
New-Item -ItemType Directory -Force .local
aws iot describe-endpoint --endpoint-type iot:Data-ATS --region ap-south-1 --query endpointAddress --output text | Set-Content -Encoding ascii .local/endpoint
```

1. CloudFormation → Stacks → angithi-raw → Outputs. Record DevicePolicyName, TableName, ApiUrl, UserPoolId and UserPoolClientId. In Resources locate the processor and reader functions. Stop if a different stack already owns the fixed Thing.
2. AWS IoT Core → Security → Certificates → Create. Use [one-click certificate creation](https://docs.aws.amazon.com/iot/latest/developerguide/device-certs-create.html). Download the certificate and private key directly to protected local storage as .local/device.pem and .local/device.key. Save [Amazon Root CA 1](https://www.amazontrust.com/repository/AmazonRootCA1.pem) as .local/ca.pem. Activate the certificate. Select it → Actions → Attach policy → choose DevicePolicyName. Actions → Attach to thing → AngithiGuardian_ESP32. Keep all keys private. Only one client can use this Thing ID at once.
3. AWS IoT Core → Test → MQTT test client → Subscribe to a topic → angithi/guardian/device-001/telemetry. Run `python -m simulator.publish_simulated_readings baseline --aws` at the root. Without --aws this prints JSON only. Check the five messages. Under Message routing → Rules check the stack's enabled rule. It [wraps the original bytes in base64](https://docs.aws.amazon.com/iot/latest/developerguide/binary-payloads.html) so Lambda can log invalid input without dumping payloads. CloudWatch → Log groups → /aws/lambda/<processor name> shows rejection warnings and invocation failures.
4. DynamoDB → Explore items → TableName → Query with deviceId equal to device-001. Match timestamps and rawAdc. Records expire via seven-day TTL. The first write per device and UTC second wins. Stop the simulator before switching to hardware.
5. Cognito → User pools → UserPoolId → Users → Create user. Use your own email, select no invitation and specify a temporary password. The pool is admin-only. All its users can view this one device. Copy web/.env.example to web/.env.local and set VITE_API_URL, VITE_USER_POOL_ID and VITE_USER_POOL_CLIENT_ID from the matching outputs. Restart Vite in mq7 mode. Sign in and choose a permanent password. Stop the local Python demo server for AWS tests.
6. Run `python -m simulator.check_aws` with Playwright installed and the configured Vite server running. Sign in in the opened browser. It publishes a simulated sample over mutual TLS, checks the matching timestamp and fields through GET /readings, and checks the rendered ADC value. Then run `python -m simulator.publish_simulated_readings critical --aws` and watch the dashboard. No SNS or Connect resources are created.
7. For [manual Amplify hosting](https://docs.aws.amazon.com/amplify/latest/userguide/manual-deploys.html), run `npm run build -- --mode mq7` in web with the AWS variables set. Zip the **contents** of dist with index.html at the archive root. Amplify → Create new app → Deploy without Git → upload that zip. For repo-connected hosting use amplify.yml with app root web, the same three AWS variables and VITE_MQ7=true. Redeploy the same SAM stack with the additional argument `--parameter-overrides AllowedOrigin=https://YOUR-AMPLIFY-HOST` using the exact origin without a trailing slash. Localhost on port 5173 remains allowed. Verify sign-in and history again on the hosted site.
8. To retire the demo, stop publishers. Detach the policy and Thing in IoT Core, deactivate and delete the demo certificate, and securely discard local credentials. Delete only the demo Amplify app. Export any history you need before `sam delete --stack-name angithi-raw --region ap-south-1` removes the table and pool. Check CloudWatch log retention and packaged S3 artifacts separately.

## Contract and hardware

For the existing Arduino sketch, install requirements-demo.txt and close Serial Monitor. Run `python -m simulator.serial_bridge COM3 --seconds 10` to inspect serial data. With GPIO 34 verified in both the wiring and sketch and the input voltage protected, append `--aws --confirmed-gpio34` to publish over the laptop's certificate-authenticated MQTT connection. Replace COM3 with the detected port. The bridge uses UTC at serial receipt, keeps one sample per second and ignores the sketch's voltage estimate. Do not run another MQTT client with the same ID. Stop the bridge and wait at least 30 seconds before running a simulated scenario. No raw reading initiates a phone call.

The telemetry topic is angithi/guardian/device-001/telemetry. Example simulated message

```json
{"deviceId":"device-001","timestamp":"2026-12-17T12:00:00Z","sensor":"xcluma-mq7","rawAdc":1834,"adcResolution":12,"analogPin":34,"readingType":"raw_adc","mode":"simulated","demoStage":"Baseline"}
```

Hardware uses mode hardware and omits demoStage. The authenticated POST /acknowledge route accepts the first timestamp of the active Call as a plain text body. POST /replay starts a fixed simulation with a 65-second lock. The simulator scripts stages independently of ADC magnitude. The trend compares with the preceding stored sample of the same mode within 15 seconds. Late arrivals do not recompute earlier results. The dashboard shows the latest contiguous mode within 120 samples. Connected means a sample arrived with a timestamp less than 15 seconds old. The firmware also publishes online/offline status without retention on angithi/guardian/device-001/status. The /commands and /events suffixes are reserved.

Confirmed inventory is an ESP32, breadboard, jumper wires and Xcluma four-pin MQ-7. AO was previously tested on GPIO 34. DO is unused. Confirm the reported GCC ground marking, VIN supply and safe AO voltage range before reconnecting. The module heater cycle and calibration remain unverified. Never generate gas for testing. This prototype cannot replace a certified alarm.

Use PlatformIO in firmware/mq7 only. The esp32dev target is an assumed generic board until verified. Run `pio run` for serial-only firmware. After confirming the board and wiring, use `pio run -t upload` and `pio device monitor -b 115200`. Expect elapsed milliseconds and 12-bit raw ADC every second. For cloud mode copy include/secrets.example.h to ignored include/secrets.h, fill in Wi-Fi, endpoint hostname and PEM blocks, then rebuild. Keep compiled images private. Networking uses a separate task with retries up to 30 seconds. Unsynchronized and stale samples are dropped. Verify continued serial output during a Wi-Fi outage and fresh timestamps after recovery.

Codex assisted with the MQ-7 profile, tests and documentation.

## Direct Wi-Fi demo

From the repository root with PlatformIO and the simulator dependencies installed, run
`python -m simulator.setup_wifi` for a compile check with dummy credentials.
For a verified classic ESP32 with a protected GPIO34 input, stop the USB bridge
and MQTT simulators, then run `python -m simulator.setup_wifi --port COM3`
with the correct port. Use a private 2.4 GHz test network. The tool uses the existing
device certificate, key, CA and endpoint in .local. Enter the password in the
terminal. Type FLASH only to replace the sketch. The temporary build is removed
on normal exit. The board retains the credentials in flash. Keep the board private
and erase it before sharing. Revoke its certificate if the device is lost.

Run `python -m simulator.check_hardware --seconds 90` to verify five new hardware
timestamps through the authenticated API and compare the latest value to the mobile
dashboard. This observer never connects to MQTT. A USB bridge publishes the same
message format, so keep it stopped when verifying direct Wi-Fi. Disconnect the board
before running a simulated replay. The prototype reports raw ADC counts only.

## MQ-2 diagnostic build and OLED

Run `python -m simulator.setup_wifi --mq2 --port COM3` for the MQ-2 test module
on the same protected GPIO34 input. Omit --mq2 when returning to the MQ-7.
The sensor type is selected at build time. The board cannot identify an analog
module automatically. Older records captured during the first MQ-2 swap still
carry the previous MQ-7 label. Exclude them from sensor comparisons.

The sketch probes SDA21 and SCK22 at addresses 0x3C and 0x3D during startup.
It assumes an SSD1306 128x64 display. An I2C acknowledgement alone cannot
establish the controller model or prove visible output. A missing display
leaves USB sampling and MQTT running. Send a single question mark over serial
at 115200 baud for display and MQTT status. No servo output is enabled.
The AWS indication reflects the MQTT client, with end-to-end delivery checked
separately via `python -m simulator.check_hardware --sensor mq2`.
