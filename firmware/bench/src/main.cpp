#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_SSD1306.h>

#ifndef LED_POLARITY
#define LED_POLARITY 0
#endif

// Display and LED rehearsal only. No sensor inputs, actuators or radio.
Adafruit_SSD1306 screen(128, 64, &Wire, -1);
constexpr uint16_t ink = SSD1306_WHITE;
constexpr uint8_t pins[] = {25, 26, 27};
struct Scene {
  const char *name;
  const char *caption;
  uint8_t rgb[3];
  unsigned seconds;
};
constexpr Scene scenes[] = {
  {"READY", "Room at rest", {0, 110, 0}, 5},
  {"WATCH", "Signal rising", {190, 150, 0}, 5},
  {"ACT", "Wake the room", {240, 45, 0}, 9},
  {"CALL", "Family alert", {220, 0, 0}, 14},
  {"RESET", "End of drill", {0, 70, 145}, 5},
};
constexpr int count = sizeof scenes / sizeof scenes[0];
int stage = 0;
uint32_t since = 0;
bool autoRun = true, connected = false;

void enter(int index) {
  stage = index;
  since = millis();
  Serial.printf("DEMO %s | %s\n", scenes[stage].name, autoRun ? "cycling" : "manual");
#if LED_POLARITY
  for (int i = 0; i < 3; i++) {
    int level = scenes[stage].rgb[i];
    ledcWrite(i, LED_POLARITY < 0 ? 255 - level : level);
  }
#endif
}

void probe() {
  connected = false;
  for (uint8_t addr : {0x3C, 0x3D}) {
    Wire.beginTransmission(addr);
    if (Wire.endTransmission() != 0) continue;
    Serial.printf("I2C device at 0x%02X. Trying SSD1306 128x64.\n", addr);
    connected = screen.begin(SSD1306_SWITCHCAPVCC, addr, false, false);
    if (connected) {
      screen.setTextColor(ink);
      screen.setTextWrap(false);
    } else Serial.println("OLED buffer initialization failed");
    return;
  }
  Serial.println("No OLED at 0x3C or 0x3D. Serial demo still running.");
}

void draw(uint32_t elapsed) {
  screen.clearDisplay();
  screen.setTextSize(1);
  screen.setCursor(1, 1);
  screen.print("ANGITHI");
  screen.setCursor(80, 1);
  screen.print("SIM DEMO");
  screen.drawFastHLine(0, 11, 128, ink);
  screen.setTextSize(2);
  screen.setCursor(1, 20);
  screen.print(scenes[stage].name);
  screen.setTextSize(1);
  screen.setCursor(1, 42);
  screen.print(scenes[stage].caption);
  // Animated model room and vent, with a rising trace or ringing indicator.
  screen.drawLine(86, 28, 104, 16, ink);
  screen.drawLine(104, 16, 122, 28, ink);
  screen.drawRect(89, 28, 31, 22, ink);
  if (stage == 1) {
    for (int i = 0; i < 23; ++i) {
      screen.drawPixel(92+i, 46-i/2-(i%3), ink);
    }
    screen.fillCircle(114, 34, 1+(elapsed/400)%2, ink);
  } else if (stage == 2 || stage == 3) {
    for (int blade = 0; blade < 4; ++blade) {
      float a = (elapsed % 1200) * TWO_PI / 1200 + blade * HALF_PI;
      screen.drawLine(104, 39, 104+roundf(8*cosf(a)), 39+roundf(8*sinf(a)), ink);
    }
    if (stage == 3 && elapsed % 1000 < 500) {
      screen.drawLine(122, 35, 126, 32, ink);
      screen.drawLine(122, 39, 127, 39, ink);
      screen.drawLine(122, 43, 126, 46, ink);
    }
  } else {
    screen.drawRect(98, 33, 13, 12, ink);
    screen.drawFastVLine(104, 33, 12, ink);
    screen.drawFastHLine(98, 39, 13, ink);
  }
  if (autoRun) {
    screen.drawRect(0, 56, 128, 7, ink);
    screen.fillRect(2, 58, elapsed * 124 / (scenes[stage].seconds * 1000), 3, ink);
  } else {
    screen.setCursor(1, 56);
    screen.print("HOLD   A = AUTO");
  }
  screen.display();
}

void setup() {
  Serial.begin(115200);
  Wire.begin(21, 22);
#if LED_POLARITY
  for (int i = 0; i < 3; i++) {
    ledcSetup(i, 5000, 8);
    ledcAttachPin(pins[i], i);
  }
#endif
  probe();
  Serial.println("0-4 hold stage | A cycle | I probe OLED");
  enter(0);
}

void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c >= '0' && c < '0'+count) { autoRun = false; enter(c-'0'); }
    if (c == 'a' || c == 'A') { autoRun = true; enter(0); }
    if (c == 'i' || c == 'I') probe();
  }
  if (autoRun && millis()-since >= scenes[stage].seconds*1000) enter((stage+1)%count);
  if (connected) draw(millis()-since);
  delay(60);
}
