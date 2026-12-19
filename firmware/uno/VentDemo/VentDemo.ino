#include "vent.h"
#include <string.h>

#if !defined(__AVR_ATmega328P__) || F_CPU != 16000000UL
#error This sketch needs a classic 16 MHz ATmega328P Uno R3.
#endif

// D9 is OC1A. Timer1 fast PWM, 16 MHz / 8 = 2 ticks per microsecond.
// The Uno sends the signal only. The motor needs a separate regulated supply.
constexpr byte signalPin = 9;
Vent vent;
int lastPulse = 0;

void drive(int pulse) {
  if (pulse == lastPulse) return;
  if (!pulse) {
    TCCR1A = 0;
    TCCR1B = 0;
    digitalWrite(signalPin, LOW);
    digitalWrite(LED_BUILTIN, LOW);
    Serial.println(F("PWM off"));
  } else if (!lastPulse) {
    TCCR1B = 0;
    TCCR1A = 0;
    TCNT1 = 0;
    ICR1 = 39999;
    OCR1A = pulse * 2;
    TCCR1A = _BV(COM1A1) | _BV(WGM11);
    TCCR1B = _BV(WGM13) | _BV(WGM12) | _BV(CS11);
  } else {
    OCR1A = pulse * 2;
  }
  if (pulse > 1500 && lastPulse <= 1500) {
    digitalWrite(LED_BUILTIN, HIGH);
    Serial.println(F("OPEN command sent"));
  }
  lastPulse = pulse;
}

void setup() {
  pinMode(signalPin, OUTPUT);
  digitalWrite(signalPin, LOW);
  pinMode(LED_BUILTIN, OUTPUT);
  digitalWrite(LED_BUILTIN, LOW);
  Serial.begin(115200);
  Serial.println(F("Uno vent ready. TEST / DRILL / CENTER / STOP"));
}

void loop() {
  static char line[16];
  static byte used;
  static uint32_t lastByte;
  uint32_t now = millis();
  if (now - lastByte > 1000) used = 0;
  if (Serial.available()) {
    char c = Serial.read();
    lastByte = now;
    if (c == '!') {
      vent.mode = Vent::Idle;
      used = 0;
    } else if (c == '\n') {
      line[used] = 0;
      used = 0;
      if (!strcmp(line, "STOP")) vent.mode = Vent::Idle;
      else {
        Vent::Mode next = !strcmp(line, "TEST") ? Vent::Test :
                          !strcmp(line, "DRILL") ? Vent::Drill :
                          !strcmp(line, "CENTER") ? Vent::Center : Vent::Idle;
        if (vent.begin(next, now)) {
          Serial.println(next == Vent::Drill ? F("Simulated Watch: opening in 4 s") : F("Starting"));
        } else Serial.println(F("Busy or invalid command"));
      }
    } else if (c != '\r' && used < sizeof(line) - 1) line[used++] = c;
  }
  drive(vent.pulse(now));
}
