# Run the hosted demonstration

1. Open the Amplify URL in two browsers. Use the demo Cognito account created by the deployment. The deployer can find the password locally in the ignored file `.local/demo-password`. Do not include credentials in the video, repository or submission.
2. On one screen, enable Voice for the prerecorded Amazon Polly Hindi prompts. Choose **Run the night** once. The second screen updates automatically. Use one publisher at a time.
3. Watch for yellow Watch and orange Act. On builds with the occupant response feature, choose **I'm awake** during Act to skip the simulated family call, or leave it unanswered to continue to step 4. A phone response needs connectivity. Any signed-in demo viewer can press it, so it does not prove the occupant is safe. The room is an illustration of the planned local outputs. The device firmware currently sends only raw samples and connection status.
4. On the second screen, choose **Press 1 to answer** during the red Call stage. Both screens should show the saved response. The contact names are fictional. The demo sends no real calls or SMS.
5. Watch Recovery and then Baseline. After 15 seconds without a new sample the dashboard reports a missing signal. Wait 65 seconds between replay starts.

The hosted button uses an authenticated Lambda to start a fixed sequence through the AWS IoT data API. It rejects a second start while a run is locked and checks for recent hardware activity. The recorded demonstration used the certificate-based MQTT publisher. Both paths use the same topic and validation, with explicit simulation labels. If testing hardware, keep all demo publishers stopped.

## Reproduce deployment from a fresh checkout

Use an isolated account and a non-root development identity with the needed CloudFormation, IAM, IoT, Lambda, DynamoDB, API Gateway, Cognito and Amplify permissions. Install requirements-demo.txt and use AWS CLI v2 login for profile angithi. The scripts create AWS resources that can incur charges. Check the budget and removal instructions in [the runbook](mq7.md).

```powershell
python -m simulator.deploy
Set-Location web
npm ci
npm run build -- --mode mq7
Set-Location ..
python -m simulator.host
python -m playwright install chromium
$env:DEMO_URL = (Get-Content .local/hosting.json -Raw | ConvertFrom-Json).origin
python -m simulator.verify_cloud
python -m simulator.check_hosted
```

The deployment creates an admin-only Cognito pool and an isolated account with email demo@example.invalid. No invitation is sent. The generated password and certificate files are private. The deployment script uses the same SAM template with inline Lambda code. The hosted script allows the Amplify origin and localhost on port 5173. Run this flow separately from manual SAM deployment.

## Recreate the video

Use the previous environment with FFmpeg installed and the DEMO_URL variable set. Wait until no replay is running. Run `python -m simulator.record --aws`, then `python -m simulator.narrate` and `python -m simulator.mix`. Narration uses Polly in Mumbai and can incur charges. The output is build/Angithi-Guardian.mp4. The opening report and safety references are in [the writeup](submission.md). The family inset uses a captured mobile viewport from the second session. The response action runs against the hosted app. The receipt card uses the returned DynamoDB row. Hindi prompts are mixed into the recording at the observed stage changes.

## Family call chain

When the night reaches Call and nobody pressed **I'm awake**, AWS calls each contact in turn until someone presses 1. The order is Rahul, then Meera, then Neighbour. If nobody answers, the dashboard shows 112 as the next step. It never dials 112. The stack parameter `CallMode` selects the behaviour:

| CallMode | What happens |
|---|---|
| `off` | The old fixed 14-second Call stage. Nobody is called. |
| `fake` (default) | Nobody is dialled. Each contact rings on screen for 12 s. **Press 1 to answer** answers as whoever is ringing. |
| `twilio` | Real calls through Twilio. A Hindi and English message says it is a drill and asks the person to press 1. Each phone rings for 25 s. A call that gets no answer, is busy, fails, or ends without the 1 key moves the chain on. Twilio's signed webhooks record the result. The dashboard button stays available as a fallback. |

Safety limits: at most three calls per run and 15 per day (an AWS counter enforces this). The webhook rejects any request without a valid Twilio signature for this account. Phone numbers stay in the SSM SecureString `/angithi/voice` and never reach DynamoDB or the browser. A Call stage ends after 240 s whatever happens.

```powershell
python -m pytest simulator/test_family_chain.py -q   # virtual clock, no network
python -m simulator.check_chain_ui                    # Chromium on the local emulator, fake calls
python -m simulator.setup_voice                       # hidden prompts, read-only Twilio checks, then SAVE to SSM
python -m simulator.deploy --origin <amplify origin> --calls twilio   # only for an approved live test
```

Twilio trial accounts can only call verified caller IDs, and each call starts with Twilio's trial announcement. The person presses any key to hear the message, then presses 1. Redeploy with `--calls fake` after live testing. Both `simulator.deploy` and `simulator.host` default to `fake`.

## Armed real-sensor demo

With the ESP32 sending live readings, **Arm sensor demo** on the dashboard takes the median of the latest readings as a baseline and arms for 10 minutes. While armed, each hardware sample gets a stage from its rise above that baseline. Watch starts at +100 counts and Act at +200. These levels come from the bench swab measurement: baseline about 145, noise about ±15, swab +200 to +550 for about 90 s. A wiring fault (a reading ≥ 2500 or ≤ 40, or a one-second jump ≥ 800) drops Watch or Act back to Armed and blocks escalation for 30 s. A loose ground read 2830, then 0. The dashboard shows *Signal jumped · check the wiring*. After 10 s in Act without **I'm awake**, the stage becomes Call and the family chain starts (fake or Twilio, following `CallMode`). Call holds while a contact is ringing. When the rise falls back below +60, the stage moves to Recovery, then back to Armed after 10 quiet seconds. The device's own samples drive the ring timeouts, so a disconnected ESP32 pauses fake-mode rings. Twilio callbacks still progress. When not armed, or after expiry, hardware stays Monitoring and never calls anyone. Trigger it only with a hand-sanitizer swab held 1–2 cm from the MQ-2. No flame, smoke, lighter gas or incense near the foam model. The thresholds measure a relative change in an uncalibrated signal, not a gas concentration.

Lambda code now ships as one zip in the private bucket `angithi-raw-code-<account>-ap-south-1`, created by `simulator.deploy`. This replaced inline code, which had reached the 51,200-byte template limit.
