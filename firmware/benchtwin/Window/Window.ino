#include <Wire.h>
#include <ESP32Servo.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

// BenchTwin only. Counts from the simulated divider, never CO ppm.
Adafruit_SSD1306 display(128, 64, &Wire, -1);
Servo vent;
int ventAngle = 0;
int baselineSamples = 0;
int level = 0;
bool oledReady = false;

void setup() {
  Serial.begin(115200);
  pinMode(34, INPUT);
  vent.attach(18);
  vent.write(0);
  Serial.println("SIM VENT | CLOSE 0");
  Wire.begin(21, 22);
  if (!display.begin(SSD1306_SWITCHCAPVCC, 0x3C)) {
    Serial.println("OLED init failed");
    return;
  }
  oledReady = true;
  display.setTextColor(SSD1306_WHITE);
  display.setTextWrap(false);
  Serial.println("ANGITHI GUARDIAN | SIMULATION");
}

void loop() {
  int raw = analogRead(34);
  // Accelerated simulation. A bad ADC sample cannot close the window.
  if (raw == 0 || raw == 4095) {
    baselineSamples = 0;
  } else {
    if (raw >= 1900) level = 2;
    else if (raw < 800) level = 0;
    else if (raw >= 950 && raw < 1750) level = 1;
    else if (raw >= 1750 && level == 0) level = 1;
    else if (raw < 950 && level == 2) level = 1;

    if (level == 2 && ventAngle == 0) {
      ventAngle = 90;
      vent.write(90);
      Serial.println("SIM VENT | OPEN 90");
    }
    if (level == 0 && ventAngle == 90) {
      baselineSamples = baselineSamples + 1;
      if (baselineSamples >= 7) {
        ventAngle = 0;
        vent.write(0);
        Serial.println("SIM VENT | CLOSE 0");
        baselineSamples = 0;
      }
    } else {
      baselineSamples = 0;
    }
  }

  Serial.print("SIM | RAW: ");
  Serial.print(raw);
  Serial.print(" | ");
  if (raw == 0 || raw == 4095) Serial.println("CHECK ADC");
  else if (level == 2) Serial.println("ACT");
  else if (level == 1) Serial.println("WATCH");
  else Serial.println("BASELINE");
  if (!oledReady) {
    delay(500);
    return;
  }
  display.clearDisplay();
  display.setTextSize(1);
  display.setCursor(0, 3);
  display.print("ANGITHI   SIMULATION");
  display.setTextSize(2);
  display.setCursor(0, 19);
  if (raw == 0 || raw == 4095) display.print("CHECK ADC");
  else if (level == 2) display.print("ACT");
  else if (level == 1) display.print("WATCH");
  else display.print("BASELINE");
  display.setTextSize(1);
  display.setCursor(0, 40);
  display.print("ADC ");
  display.print(raw);
  display.setCursor(60, 40);
  if (ventAngle == 90) display.print("VENT 90");
  else display.print("VENT 0");
  display.drawRect(0, 53, 128, 10, SSD1306_WHITE);
  int width = raw * 124 / 2600;
  if (width > 124) width = 124;
  if (width > 0) display.fillRect(2, 55, width, 6, SSD1306_WHITE);
  display.display();
  delay(500);
}
