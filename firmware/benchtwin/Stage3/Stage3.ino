#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

// BenchTwin only. Counts from the simulated divider, never CO ppm.
Adafruit_SSD1306 display(128, 64, &Wire, -1);
int level = 0;
bool oledReady = false;

void setup() {
  Serial.begin(115200);
  pinMode(34, INPUT);
  pinMode(25, OUTPUT);
  pinMode(26, OUTPUT);
  pinMode(27, OUTPUT);
  digitalWrite(25, HIGH);
  digitalWrite(26, HIGH);
  digitalWrite(27, HIGH);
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
  // Separate upward and downward boundaries keep small fluctuations quiet.
  if (raw >= 1900) level = 2;
  else if (raw < 800) level = 0;
  else if (raw >= 950 && raw < 1750) level = 1;
  else if (raw >= 1750 && level == 0) level = 1;
  else if (raw < 950 && level == 2) level = 1;

  // Common anode RGB: LOW lights a channel. No actuators or cloud.
  digitalWrite(25, level > 0 ? LOW : HIGH);
  digitalWrite(26, level < 2 ? LOW : HIGH);
  digitalWrite(27, HIGH);
  if (raw == 0 || raw == 4095) {
    digitalWrite(25, HIGH);
    digitalWrite(26, HIGH);
    digitalWrite(27, LOW);
  }

  Serial.print("SIM | RAW: ");
  Serial.print(raw);
  Serial.print(" | ");
  // Print literals directly so BenchTwin never reassigns a const char pointer.
  if (raw == 0 || raw == 4095) Serial.println("CHECK ADC");
  else if (level == 2) Serial.println("HIGH");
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
  else if (level == 2) display.print("HIGH");
  else if (level == 1) display.print("WATCH");
  else display.print("BASELINE");
  display.setTextSize(1);
  display.setCursor(0, 40);
  display.print("D34  RAW ");
  display.print(raw);
  display.drawRect(0, 53, 128, 10, SSD1306_WHITE);
  int width = raw * 124 / 2600;
  if (width > 124) width = 124;
  if (width > 0) display.fillRect(2, 55, width, 6, SSD1306_WHITE);
  display.display();
  delay(500);
}
