# Angithi Guardian

## What happens if nobody wakes up?

On a winter night in Alipur, Delhi, a family went to sleep with a coal brazier burning indoors. Four people died. [The Indian Express reported the incident on 14 January 2024](https://indianexpress.com/article/cities/delhi/angithi-left-burning-4-of-a-family-suffocate-to-death-at-house-in-outer-delhis-alipur-9108804/). [Carbon monoxide has no smell or colour](https://www.cdc.gov/carbon-monoxide/about/index.html). If someone sleeps through a warning, a relative in another room or city may have no idea anything is wrong.

We built Angithi Guardian to test how a warning could reach that relative and how the family could confirm someone responded.

## One night in 49 samples

Our simulator sends one reading per second. The dashboard turns yellow at Watch. At Act, an illustrated room opens its vent, starts a fan and plays a Hindi warning. At Call, the family view offers a simulated call. Pressing 1 on another screen saves the response and updates both views. The graph falls in a scripted recovery. When publishing stops, the interface flags the missing signal.

The family response is real data. During our filmed run, the simulated Call reading reached DynamoDB at 17:30:42 UTC on 17 December 2026. A second browser acknowledged it at 17:30:54 UTC, twelve seconds later.

## What AWS does

We deployed in Mumbai. The simulator published over MQTT with an X.509 certificate. AWS IoT Core forwarded messages to Lambda, which validated the payload and stored raw values in DynamoDB. API Gateway and Cognito restrict history and response access to signed-in users. Amplify hosts the React dashboard. Amazon Polly generated the Hindi clips and narrated our recording. A hosted replay also lets an authorized viewer launch a fixed simulation from their phone.

## Where the prototype stops

The ESP32 firmware samples the MQ-7 on GPIO 34 independently of network retries. We compiled it and tested the cloud workflow with simulated data. The MQ-7 has no verified calibration. We never convert ADC readings to ppm. The stages, room outputs, contact escalation and recovery are simulated. No physical actuator or real call was tested. A calibrated reference, verified heater cycle, electrical checks and supervised hardware trials come next. Never rely on this prototype for life safety.

## Tools

We used Claude Code and OpenAI Codex for implementation, review, tests, deployment and demo preparation. Amazon Polly provided synthetic speech.
