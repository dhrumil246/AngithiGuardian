# Standalone Uno R3 vent rehearsal

This is a local demonstration for a classic 16 MHz ATmega328P Uno. The ESP32
continues to handle sensing, OLED and AWS independently. There is no automatic
link to the sensor or cloud. The Uno uses Timer1 and D9.

1. Leave the motor disconnected. Connect the Uno to USB with the A-to-B cable.
   Upload VentDemo/VentDemo.ino only after confirming that the old sketch can be
   replaced. Select Arduino Uno, then open serial at 115200 baud with newline.
2. Send DRILL. With no motor attached, the built-in LED should light after
   about four seconds and go out two seconds later. This tests timing only.
3. Disconnect all power before wiring. Connect the orange servo signal to Uno
   D9. Connect brown to external supply negative and Uno GND. Red goes only to
   the verified regulated 5 V servo supply. Keep that positive rail separate
   from both controller boards. Keep the horn free and clear.
4. Power the Uno and servo. Send TEST once. The command centres the shaft,
   ramps from 1500 to 1750 microseconds and returns to centre before PWM stops.
   Confirm movement visually. Disconnect motor power immediately if it binds,
   buzzes persistently or causes resets. STOP or ! disables the control pulses.
   It does not cut motor power.
5. Establish direction and safe travel without a linkage. CENTER requests the
   reference position for 900 ms. DRILL simulates Watch for four seconds,
   commands the opening movement over one second, holds for one second and
   stops PWM. The flap may relax after the pulses stop. There is no position
   measurement. Do not attach the flap until the linkage and stops are checked.

Build with `arduino-cli compile --fqbn arduino:avr:uno firmware/uno/VentDemo`.
Compile and run test_vent.cpp on a host C++11 compiler to check timing,
startup, cancellation, busy rejection and timer rollover.
