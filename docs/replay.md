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
