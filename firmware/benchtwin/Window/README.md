# Virtual window test

Open [Angithi-Window.btw](../Angithi-Window.btw) as a new BenchTwin project. Expect six parts and thirteen wires. The servo came from the Stage 3 export, where it had no wires. Its provisional simulation terminals are SIG to D18, VCC to VIN and GND to GND. Verify these against the imported labels. Preserve the original sensor and display wiring. Do not use the simulator power connections as a physical wiring guide.

Run 10%, 50%, 90%, 50%, 10%. Hold each setting for five seconds. Expect 0, 0, 90, 90, 0 degrees. The display and serial monitor report commanded angles only. Check the visible servo arm separately. At ACT the command opens immediately. Seven consecutive baseline readings at 500 ms intervals close the virtual vent. WATCH, ACT or an ADC endpoint interrupts that countdown. The shortened delay is for simulation only. Restarting the simulation resets the angle to zero.

The existing simulated AWS log replay reads the stage lines and ignores the additional SIM VENT diagnostics. It does not command the motor or confirm position. No AWS connection is needed to run this project.
