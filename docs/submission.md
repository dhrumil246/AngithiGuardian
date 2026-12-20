# Angithi Guardian

## What happens if nobody wakes up?

On a winter night in Alipur, Delhi, a family went to sleep with a coal brazier burning indoors. Four people died. [The Indian Express reported the incident on 14 January 2024](https://indianexpress.com/article/cities/delhi/angithi-left-burning-4-of-a-family-suffocate-to-death-at-house-in-outer-delhis-alipur-9108804/). [Carbon monoxide has no smell or colour](https://www.cdc.gov/carbon-monoxide/about/index.html). If someone sleeps through a warning, a relative in another room or city may have no idea anything is wrong.

We built Angithi Guardian to test how a warning could reach that relative and how the family could confirm someone responded.

## From a miniature house to a real phone

[Watch the WinterHacks demonstration](https://youtu.be/2RBTKclk8K0)

On 19 December, the physical MQ-2 triggered Watch, Act and Call during an armed test. The first contact did not press 1. The second contact did, and AWS recorded that response.

For the filmed drill on 20 December we replayed a scripted signal through AWS and limited the real Twilio call to one consenting recipient. The Call stage began at 06:11:10 UTC. At 06:11:54 UTC, DynamoDB recorded a phone acknowledgement. The 44 seconds include call setup and the recipient's response. The video illustrates the gas and rising OLED values and combines a screen recording with separately captured call audio.

## What AWS does

We deployed in Mumbai. The simulator published over MQTT with an X.509 certificate. AWS IoT Core forwarded messages to Lambda, which validated the payload and stored raw values in DynamoDB. API Gateway and Cognito restrict history and response access to signed-in users. Amplify hosts the React dashboard. Amazon Polly generated the Hindi clips and narrated our recording. A hosted replay also lets an authorized viewer launch a fixed simulation from their phone.

## Where the prototype stops

The ESP32 sends raw GPIO34 readings over Wi-Fi and displays them on an OLED. We verified the MQ-2 label and readings on the authenticated dashboard. The earlier MQ-7 test produced readings near the ADC floor. Neither sensor has a verified calibration. We never convert ADC readings to ppm.

The room outputs (vent, fan, heater cut and room voice) are simulated, and the window is not a physical actuator. The 20 December update makes phone-free rehearsals the default. An explicit confirmation enables real calls for one drill. AWS called verified Twilio trial numbers one after another, and a contact pressed 1 on the phone. That happened in a scripted run and in a run triggered by the real MQ-2 while armed. The stages follow a rise in an uncalibrated signal, not a CO level. 112 is never dialled. Never rely on this prototype for life safety.

## What changed after the live test

The dashboard keeps the current family response available through sensor gaps. The server prevents duplicate chains, rejects unstable baselines and stops escalation after cancellation. We retested these changes with fake contacts and verified the cloud-to-OLED display path on the physical device. The filmed single-contact drill also verified the phone callback after these changes.

## Tools

We used Claude Code and OpenAI Codex for implementation, review, tests, deployment and demo preparation. Amazon Polly provided synthetic speech.
