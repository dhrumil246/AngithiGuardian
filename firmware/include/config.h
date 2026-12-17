#pragma once
// Pins and tuning knobs. ADC pins are on ADC1 (32 to 39): ADC2 stops working while Wi-Fi is on.

#define FW_VERSION "0.1"
#define SETUP_AP "AngithiGuardian-setup"  // Wi-Fi setup page the device opens when it has no network

// CO sensor (ZE07-CO) on UART2. On WROVER boards 16/17 drive PSRAM: use 32/33.
#define PIN_CO_RX 16
#define PIN_CO_TX 17

#define PIN_MQ2 34           // MQ-2 analog out through a 10k/20k divider (5 V heater)
#define PIN_ANGITHI 35       // NTC thermistor beside the angithi, -1 if not fitted
#define PIN_BATTERY 39       // battery through a 1:1 divider, -1 if mains only
#define PIN_DOOR 13          // reed switch to GND: magnet near = door closed
#define PIN_VENT_REED 14     // reed switch to GND: magnet near = flap open
#define PIN_BUTTON 27        // "I'm awake" button to GND
#define PIN_SERVO 18         // SG90 on the window vent
#define PIN_FAN 19           // fan MOSFET or relay
#define PIN_HEATER 23        // relay on the room heater's supply
#define PIN_BUZZER 21        // active buzzer
#define PIN_LED 4            // one WS2812 / NeoPixel
#define PIN_I2S_BCLK 26      // MAX98357 amplifier
#define PIN_I2S_LRC 25
#define PIN_I2S_DIN 22

#define RELAY_ACTIVE_LOW true   // most cheap relay boards switch on a LOW input
#define SERVO_CLOSED 0          // degrees: tune on the real flap
#define SERVO_OPEN 90

#define ANGITHI_LIT_RAW 2500    // ADC reading (0 to 4095) above which the angithi counts as lit: tune by the stove
#define MQ2_FAULT_LOW 50        // MQ-2 readings outside these mean a broken wire
#define MQ2_FAULT_HIGH 4000
#define AUDIO_GAIN 0.6f

#define WARMUP_MS (3UL * 60 * 1000)        // ZE07 settles after power on; readings are ignored until then
#define CO_SILENT_MS 10000                 // no valid frame this long = sensor fault
#define TELEMETRY_MS 5000
#define MANUAL_VENT_MS (10UL * 60 * 1000)  // vent or fan turned on from the app stays on this long
#define VENT_TRAVEL_MS 1500
#define BUTTON_WAIT_MS 60000               // self-test waits this long for the button press
