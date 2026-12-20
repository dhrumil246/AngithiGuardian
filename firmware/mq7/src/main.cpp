#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_SSD1306.h>
#include <atomic>
#include <WiFiClientSecure.h>
#include <PubSubClient.h>
#include <time.h>
#if __has_include("secrets.h")
#include "secrets.h"
#else
#include "secrets.example.h"
#undef NETWORK_ENABLED
#define NETWORK_ENABLED 0
#endif

constexpr unsigned SAMPLE_MS = 1000;
constexpr int PIN_ADC = 34;
constexpr char STATUS_TOPIC[] = "angithi/guardian/device-001/status";
constexpr char TOPIC[] = "angithi/guardian/device-001/telemetry";
// Text from AWS for the OLED: stage changes of the armed demo and who is answering the family call.
constexpr char ALERT_TOPIC[] = "angithi/guardian/device-001/alert";
constexpr unsigned long ALERT_MS = 120000;
struct Alert { char title[24]; char detail[32]; bool blink; unsigned long at; };
Alert alert{};
portMUX_TYPE alertLock = portMUX_INITIALIZER_UNLOCKED;
struct Sample { int raw; time_t utc; };
QueueHandle_t latest;
#ifdef USE_MQ2
constexpr char sensorId[] = "mq2";
constexpr char sensorLabel[] = "MQ-2";
#else
constexpr char sensorId[] = "xcluma-mq7";
constexpr char sensorLabel[] = "MQ-7";
#endif
std::atomic<bool> brokerOnline{false};
Adafruit_SSD1306 oled(128, 64, &Wire, -1);
bool hasDisplay = false;

void startDisplay() {
  Wire.begin(21, 22);
  Wire.setTimeOut(25);
  for (uint8_t address : {0x3C, 0x3D}) {
    Wire.beginTransmission(address);
    if (Wire.endTransmission() != 0) continue;
    if (!oled.begin(SSD1306_SWITCHCAPVCC, address, false, false)) break;
    hasDisplay = true;
    oled.setTextColor(SSD1306_WHITE);
    oled.setTextWrap(false);
    Serial.printf("OLED I2C ACK 0x%02X, using SSD1306 128x64\n", address);
    return;
  }
  Serial.println("OLED unavailable on SDA21 SCK22");
}

// Copies a string value from the backend's flat JSON. Non-ASCII becomes '?', so the font can draw it.
void field(const char* json, const char* key, char* out, size_t size) {
  char pattern[16];
  snprintf(pattern, sizeof pattern, "\"%s\":\"", key);
  const char* p = strstr(json, pattern);
  size_t n = 0;
  if (p)
    for (p += strlen(pattern); *p && *p != '"' && n + 1 < size; ++p) out[n++] = *p >= 32 && *p < 127 ? *p : '?';
  out[n] = 0;
}

void onAlert(char*, byte* payload, unsigned length) {
  char json[256];
  length = min(length, (unsigned)sizeof json - 1);
  memcpy(json, payload, length);
  json[length] = 0;
  Alert next{};
  field(json, "title", next.title, sizeof next.title);
  field(json, "detail", next.detail, sizeof next.detail);
  next.blink = strstr(json, "\"blink\":true") != nullptr;
  next.at = millis();
  portENTER_CRITICAL(&alertLock);
  alert = next;
  portEXIT_CRITICAL(&alertLock);
  Serial.printf("Alert: %s | %s\n", next.title, next.detail);
}

void statusLine(int y) {
  oled.setCursor(3, y);
  oled.print(!NETWORK_ENABLED ? "USB only" : WiFi.status() != WL_CONNECTED ?
             "Wi-Fi offline" : brokerOnline.load() ? "AWS IoT connected" : "AWS connecting...");
}

void render(int raw) {
  if (!hasDisplay) return;
  Alert a;
  portENTER_CRITICAL(&alertLock);
  a = alert;
  portEXIT_CRITICAL(&alertLock);
  oled.clearDisplay();
  if (a.title[0] && millis() - a.at < ALERT_MS) {
    // The title fills the top 16 rows, the yellow band on two-colour modules.
    const size_t len = strlen(a.title);
    oled.setTextSize(len <= 10 ? 2 : 1);
    oled.setCursor(len <= 10 ? (128 - 12 * len) / 2 : 0, len <= 10 ? 0 : 4);
    oled.print(a.title);
    oled.setTextSize(1);
    oled.setCursor(0, 22);
    oled.print(a.detail);
    oled.setCursor(3, 38);
    oled.printf("%s ADC %d", sensorLabel, raw);
    statusLine(53);
    oled.invertDisplay(a.blink && millis() / 1000 % 2);
    oled.display();
    return;
  }
  oled.invertDisplay(false);
  oled.setTextSize(1);
  oled.setCursor(16, 3);
  oled.print("ANGITHI GUARDIAN");
  oled.drawFastHLine(0, 14, 128, SSD1306_WHITE);
  oled.setCursor(3, 22);
  oled.printf("%s ADC", sensorLabel);
  oled.setTextSize(2);
  oled.setCursor(75, 19);
  oled.print(raw);
  oled.setTextSize(1);
  statusLine(39);
  oled.setCursor(3, 53);
  oled.print(raw <= 3 || raw == 4095 ? "CHECK SIGNAL" : "Uncalibrated demo");
  oled.display();
}

// TLS handshakes and retries run outside the Arduino sampling loop.
void network(void*) {
  WiFiClientSecure tls;
  tls.setCACert(CA);
  tls.setCertificate(CERT);
  tls.setPrivateKey(KEY);
  PubSubClient mqtt(tls);
  mqtt.setServer(ENDPOINT, 8883);
  mqtt.setBufferSize(512);
  mqtt.setCallback(onAlert);
  WiFi.mode(WIFI_STA);
  WiFi.begin(SSID, PASSWORD);
  configTime(0, 0, "pool.ntp.org", "time.google.com");
  unsigned retry = 1000;
  int last = -1;
  for (;;) {
    int state = WiFi.status();
    if (last != state) {
      Serial.printf("Wi-Fi status %d\n", state);
      if (state == WL_NO_SSID_AVAIL) Serial.println("Network not found. Check the 2.4 GHz hotspot name.");
      if (state == WL_CONNECTED) Serial.println("Wi-Fi joined. Waiting for UTC and AWS IoT.");
      last = state;
    }
    if (state != WL_CONNECTED || time(nullptr) < 1700000000 || !mqtt.connected()) {
      brokerOnline = false;
      if (state != WL_CONNECTED) WiFi.reconnect();
      else if (time(nullptr) >= 1700000000 &&
               // The device policy permits ordinary publishes (including the will) and the alert subscription.
               mqtt.connect("AngithiGuardian_ESP32", STATUS_TOPIC, 1, false,
                            "{\"mode\":\"hardware\",\"state\":\"offline\"}")) {
        mqtt.publish(STATUS_TOPIC, "{\"mode\":\"hardware\",\"state\":\"online\"}", false);
        Serial.println(mqtt.subscribe(ALERT_TOPIC, 1) ? "MQTT connected, alerts subscribed" : "MQTT connected, alert subscribe failed");
        retry = 1000;
        continue;
      }
      if (state == WL_CONNECTED && time(nullptr) >= 1700000000)
        Serial.printf("MQTT connection failed (%d)\n", mqtt.state());
      delay(retry);
      retry = min(30000U, retry * 2);
      continue;
    }
    if (!mqtt.loop()) {
      brokerOnline = false;
      continue;
    }
    Sample s;
    if (xQueueReceive(latest, &s, pdMS_TO_TICKS(100)) != pdTRUE ||
        s.utc < 1700000000 || time(nullptr) - s.utc > 1) continue;
    struct tm t;
    gmtime_r(&s.utc, &t);
    char stamp[24], payload[300];
    strftime(stamp, sizeof stamp, "%Y-%m-%dT%H:%M:%SZ", &t);
    snprintf(payload, sizeof payload,
      R"({"deviceId":"device-001","timestamp":"%s","sensor":"%s","rawAdc":%d,"adcResolution":12,"analogPin":34,"readingType":"raw_adc","mode":"hardware"})",
      stamp, sensorId, s.raw);
    brokerOnline = mqtt.publish(TOPIC, payload);
    if (!brokerOnline.load()) Serial.println("MQTT publish failed");
  }
}

void setup() {
  Serial.begin(115200);
  analogReadResolution(12);
  startDisplay();
  if (NETWORK_ENABLED) {
    latest = xQueueCreate(1, sizeof(Sample));
    if (latest && xTaskCreate(network, "mqtt", 12288, nullptr, 1, nullptr) != pdPASS)
      Serial.println("Network task unavailable");
  } else Serial.println("Serial only");
}

void loop() {
  const unsigned started = millis();
  Sample s{analogRead(PIN_ADC), time(nullptr)};
  if (s.raw < 0 || s.raw > 4095) Serial.println("Invalid ADC");
  else {
    Serial.printf("%lu ms | Raw %s ADC: %d\n", millis(), sensorLabel, s.raw);
    if (latest) xQueueOverwrite(latest, &s);
    render(s.raw);
    if (Serial.available() && Serial.read() == '?')
      Serial.printf("OLED %s | MQTT %s\n", hasDisplay ? "ACK" : "missing", brokerOnline.load() ? "online" : "offline");
  }
  const unsigned elapsed = millis() - started;
  delay(elapsed < SAMPLE_MS ? SAMPLE_MS - elapsed : 1);
}
