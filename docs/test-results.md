# Verification checklist

- [x] Simulator and contract
- [x] Processor and storage
- [x] Infrastructure validation
- [x] Dashboard and local replay
- [x] Firmware compilation
- [ ] Live AWS round trip
- [ ] Physical board and serial

## 17 December 2026 · Windows

- Python 3.12 passed 17 MQ-7 tests and 15 existing backend tests. Moto emulated DynamoDB. These tests bypass the network and IoT broker.
- cfn-lint passed for ap-south-1. SAM translation with a placeholder S3 code location produced 14 resources including the IoT trigger and invoke permission.
- npm production builds passed for both default and mq7 modes. Oxlint passed. Chromium at 390 px showed simulated Baseline, Watch, Act and Call. At 1280 px it showed No recent signal after publishing stopped.
- PlatformIO esp32dev built both serial-only and network-enabled images using placeholder secrets. No serial port was detected. Sensor calibration, heater operation, Wi-Fi recovery and TLS on the board are unverified.
- No AWS credentials resolved through boto3. No cloud resources were created. MQTT delivery, Cognito, hosted dashboard and end-to-end AWS smoke test remain pending. See the [runbook](mq7.md).
