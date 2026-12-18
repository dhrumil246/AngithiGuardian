# Core simulation

Import [Angithi-Core.btw](../Angithi-Core.btw) into BenchTwin. The ESP32, virtual gas module, two 10 kOhm resistors and OLED use the original ten connections. The embedded sketch assumes a 128x64 SSD1306 at 0x3C. No RGB, servo, buzzer, credentials or network are required on the virtual device.

Run a 10%, 50%, 90%, 10% sweep, holding each for five seconds. Check the OLED and the 115200 serial monitor for BASELINE, WATCH, ACT and BASELINE. ACT matches the hosted dashboard. The counts are simulation bands, never calibrated CO measurements. Stop if CHECK ADC appears.

## Replay a saved serial log

Save the complete BenchTwin serial output from startup as core.txt. From the repository root with the demo Python environment activated, run the first command to preview. The second publishes to the configured isolated AWS demo stack and checks the signed-in Amplify UI. It requires the local demo credentials, device certificate and Playwright Chromium used by the existing hosted tests.

~~~powershell
python -m simulator.benchtwin core.txt
python -m simulator.benchtwin core.txt --aws
~~~

The replay chooses the middle recorded sample in each consecutive stage, stamps it at publish time and marks it simulated. It uses the existing raw demo schema. The earlier Gas Sensor log format is accepted too. No continuous connection to BenchTwin exists. A simulation cannot verify physical sensor behavior. Use only one publisher and leave the device idle for 65 seconds before replay. The hosted history retains the final sample and shows a stale signal after 15 seconds without updates. Screenshots go to build/core-*.png. No calls, messages or physical actions occur.
