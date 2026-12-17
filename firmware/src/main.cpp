// Room device: reads CO, protects the room on its own (no Wi-Fi needed), reports to AWS IoT Core.
// The cloud contract is in backend/README.md ("Register a room device").
#include <Adafruit_NeoPixel.h>
#include <Arduino.h>
#include <ArduinoJson.h>
#include <AudioFileSourceLittleFS.h>
#include <AudioGeneratorMP3.h>
#include <AudioOutputI2S.h>
#include <ESP32Servo.h>
#include <LittleFS.h>
#include <Preferences.h>
#include <PubSubClient.h>
#include <WiFiClientSecure.h>
#include <WiFiManager.h>

#include "config.h"
#include "logic.h"
#if __has_include("secrets.h")
#include "secrets.h"
#else
#include "secrets.example.h"
#endif

using namespace ag;

WiFiManager wm;
WiFiClientSecure net;
PubSubClient mqtt(net);
Servo vent;
Adafruit_NeoPixel led(1, PIN_LED, NEO_GRB + NEO_KHZ800);
Preferences prefs;  // survives a reboot: a cut heater stays cut
AudioOutputI2S *out;
AudioGeneratorMP3 *mp3;
AudioFileSourceLittleFS *clip;

const String TOPIC_TELEMETRY = String("ag/") + THING_NAME + "/telemetry";
const String SHADOW = String("$aws/things/") + THING_NAME + "/shadow";

Room room;
Bedtime bedtime;
float ppm = 0;
uint32_t lastFrame = 0, manualVentUntil = 0, manualFanUntil = 0, lastPublish = 0;
bool publishNow = false, justTested = false;
bool fanOn = false, heaterOn = true, ventCommanded = false;
uint8_t announceLeft = 0;

// ---------- sensors

bool low(int pin) { return pin >= 0 && digitalRead(pin) == LOW; }
bool doorClosed() { return low(PIN_DOOR); }
bool ventFlapOpen() { return low(PIN_VENT_REED); }
bool angithiLit() { return PIN_ANGITHI >= 0 && analogRead(PIN_ANGITHI) > ANGITHI_LIT_RAW; }
int mq2Raw() { return analogRead(PIN_MQ2); }

int batteryPct() {
  float volts = analogReadMilliVolts(PIN_BATTERY) * 2 / 1000.0f;  // 1:1 divider
  return constrain(int((volts - 3.3f) / (4.2f - 3.3f) * 100), 0, 100);
}

void readCo() {
  static uint8_t f[9];
  static uint8_t n = 0;
  while (Serial2.available()) {
    uint8_t b = Serial2.read();
    if (n == 0 && b != 0xFF) continue;  // wait for a frame start
    f[n++] = b;
    if (n < 9) continue;
    n = 0;
    float v;
    if (parseZe07(f, v)) ppm = v, lastFrame = millis();
  }
}

bool warmedUp = false;  // latched once, so the millis() wrap every 49 days never looks like a fresh boot
bool frameFresh(uint32_t now) { return lastFrame && now - lastFrame < CO_SILENT_MS; }
bool coReady(uint32_t now) { return warmedUp && frameFresh(now); }

// ---------- self-test: vent, fan, heater relay, speaker, then a button press

enum { T_VENT, T_FAN, T_RELAY, T_SPEAKER, T_BUTTON, T_COUNT };
const char *TEST_PART[T_COUNT] = {"Vent servo", "Fan", "Heater relay", "Speaker", "“I’m awake” button"};
struct Result { bool ran = false, ok = false; String detail; } results[T_COUNT];
int8_t testStep = -1;
uint32_t stepAt = 0;
bool stepEntered = false, buttonSeen = false, testVent = false, testFan = false, testHeaterOff = false;

const char *status(uint32_t now) {
  if (testStep >= 0) return "test";
  if (!warmedUp) return "warming";
  if (!frameFresh(now)) return "fault";
  return nullptr;
}

bool play(const char *path);

void nextStep(bool ok, const char *detail) {
  results[testStep].ran = true;
  results[testStep].ok = ok;
  results[testStep].detail = detail;
  stepAt = millis();
  stepEntered = false;
  if (++testStep < T_COUNT) return;
  testStep = -1;
  justTested = publishNow = true;
}

void startTest() {
  if (room.level >= WATCH) return;  // never test over a real alarm
  testStep = 0;
  stepAt = millis();
  stepEntered = buttonSeen = false;
  publishNow = true;
}

void runTest(uint32_t now) {
  if (testStep < 0) return;
  if (room.level >= WATCH) {  // CO rose mid-test: drop it, the alarm comes first
    testStep = -1;
    testVent = testFan = testHeaterOff = false;
    return;
  }
  bool first = !stepEntered;
  stepEntered = true;
  uint32_t t = now - stepAt;
  switch (testStep) {
    case T_VENT:
      testVent = true;
      if (t < VENT_TRAVEL_MS) return;
      testVent = false;
      if (ventFlapOpen()) nextStep(true, "Opened and closed in test, confirmed by the flap switch");
      else nextStep(false, "Flap switch did not see the vent open");
      return;
    case T_FAN:
      testFan = true;
      if (t < 3000) return;
      testFan = false;
      nextStep(true, "Ran 3 s in test");
      return;
    case T_RELAY:
      testHeaterOff = true;
      if (t < 1000) return;
      testHeaterOff = false;
      nextStep(true, "Clicked in test");
      return;
    case T_SPEAKER:
      if (first && !play("/test.mp3")) return nextStep(false, "Voice clip missing: run uploadfs");
      if (mp3->isRunning() && t < 10000) return;
      nextStep(true, "Test phrase played");
      return;
    case T_BUTTON:
      if (buttonSeen) return nextStep(true, "Pressed in the last test");
      if (t >= BUTTON_WAIT_MS) nextStep(false, "Not pressed within a minute");
      return;
  }
}

// ---------- outputs

void setRelay(int pin, bool on) { digitalWrite(pin, on != RELAY_ACTIVE_LOW ? HIGH : LOW); }

void applyOutputs(uint32_t now) {
  ventCommanded = room.ventOpen || int32_t(manualVentUntil - now) > 0 || testVent;
  fanOn = room.ventOpen || int32_t(manualFanUntil - now) > 0 || testFan;
  heaterOn = !room.heaterCut && !testHeaterOff;
  vent.write(ventCommanded ? SERVO_OPEN : SERVO_CLOSED);
  setRelay(PIN_FAN, fanOn);
  setRelay(PIN_HEATER, heaterOn);
}

bool play(const char *path) {
  if (mp3->isRunning()) mp3->stop();
  delete clip;
  clip = new AudioFileSourceLittleFS(path);
  if (!clip->isOpen()) return false;
  return mp3->begin(clip, out);
}

void sound(uint32_t now) {
  if (mp3->isRunning() && !mp3->loop()) mp3->stop();
  Sound s = room.sound(now);
  static uint32_t lastVoice = 0;
  if (s != QUIET && !mp3->isRunning() && now - lastVoice > 8000) {
    play(s == SIREN ? "/danger.mp3" : "/wake.mp3");
    lastVoice = now;
  }
  if (s == QUIET && announceLeft && !mp3->isRunning() && now - lastVoice > 3000) {
    play("/announce.mp3");
    announceLeft--;
    lastVoice = now;
  }
  bool beep = false;
  if (s == SIREN) beep = (now / 400) % 2;
  else if (s == WAKE) beep = now % 3000 < 150;
  else if (warmedUp && !coReady(now) && testStep < 0) beep = now % 60000 < 100;  // fault chirp once a minute
  digitalWrite(PIN_BUZZER, beep && !mp3->isRunning());
}

void showLed(uint32_t now) {
  const char *st = status(now);
  uint32_t c;
  bool on = true;
  if (st && !strcmp(st, "test")) c = led.Color(60, 60, 60), on = (now / 500) % 2;
  else if (st && !strcmp(st, "fault")) c = led.Color(80, 0, 80);
  else if (st) c = led.Color(0, 0, 60);  // warming
  else if (room.level == DANGER) c = led.Color(255, 0, 0), on = (now / 150) % 2;
  else if (room.level == ACT) c = led.Color(255, 60, 0), on = (now / 500) % 2;
  else if (room.level == WATCH) c = led.Color(120, 70, 0);
  else c = led.Color(0, 20, 0);
  static uint32_t shown = 1;
  uint32_t want = on ? c : 0;
  if (want == shown) return;  // show() pauses interrupts: only on change, so audio stays clean
  led.setPixelColor(0, want);
  led.show();
  shown = want;
}

void readButton(uint32_t now) {
  static bool was = false;
  static uint32_t changedAt = 0;
  bool down = low(PIN_BUTTON);
  if (down == was || now - changedAt < 50) return;
  was = down;
  changedAt = now;
  if (!down) return;
  if (testStep == T_BUTTON) buttonSeen = true;
  room.pressAwake(now);
  announceLeft = 0;
  if (mp3->isRunning()) mp3->stop();
  publishNow = true;
}

// ---------- cloud

void item(JsonArray h, const char *part, bool ok, const char *status, const String &detail) {
  JsonObject o = h.add<JsonObject>();
  o["part"] = part;
  o["ok"] = ok;
  o["status"] = status;
  o["detail"] = detail;
}

void publishTelemetry(uint32_t now) {
  JsonDocument d;
  bool ready = coReady(now);
  const char *st = status(now);
  // While warming up the reading goes out too: the backend ignores a low one but always acts on a high one.
  d["ppm"] = frameFresh(now) ? roundf(ppm * 10) / 10 : 0;
  if (st) d["status"] = st;
  d["door"] = doorClosed() ? "closed" : "open";
  d["angithi"] = angithiLit() ? "lit" : "off";
  d["vent"] = ventCommanded ? "open" : "closed";
  d["fan"] = fanOn;
  d["heater"] = heaterOn;
  d["rssi"] = WiFi.RSSI();
  d["awake"] = room.awake;
  d["fw"] = FW_VERSION;
  int mq2 = mq2Raw();
  d["smoke"] = mq2 * 100 / 4095;
  if (PIN_BATTERY >= 0) d["battery"] = batteryPct();
  if (justTested) d["tested"] = true;

  JsonArray h = d["health"].to<JsonArray>();
  if (!warmedUp) item(h, "CO sensor (ZE07)", true, "Warming up", String((WARMUP_MS - millis()) / 1000) + " s left");
  else if (ready) item(h, "CO sensor (ZE07)", true, "Working", String(ppm, 1) + " ppm, a reading every second");
  else item(h, "CO sensor (ZE07)", false, "No data", "No reading for 10 s: check the wiring");
  bool mq2ok = mq2 > MQ2_FAULT_LOW && mq2 < MQ2_FAULT_HIGH;
  item(h, "Smoke and LPG (MQ-2)", mq2ok, mq2ok ? "Working" : "Check wiring", String(mq2 * 100 / 4095) + "% of range");
  item(h, "Door sensor", true, "Working", doorClosed() ? "Closed" : "Open");
  if (PIN_ANGITHI >= 0) item(h, "Angithi sensor", true, "Working", angithiLit() ? "Lit" : "No flame");
  for (int i = 0; i < T_COUNT; i++) {
    const Result &r = results[i];
    item(h, TEST_PART[i], !r.ran || r.ok, !r.ran ? "Not tested yet" : r.ok ? "Working" : "Failed", r.detail);
  }
  if (PIN_BATTERY >= 0) item(h, "Battery", batteryPct() > 20, (String(batteryPct()) + "%").c_str(), "");
  int rssi = WiFi.RSSI();
  item(h, "Wi-Fi", rssi > -80, rssi > -67 ? "Strong" : rssi > -80 ? "Fair" : "Weak", String(rssi) + " dBm");

  String body;
  serializeJson(d, body);
  if (mqtt.publish(TOPIC_TELEMETRY.c_str(), body.c_str())) justTested = false;
}

// Shadow: the app and the escalation Lambda set desired.vent / fan / heater / selftest / announce. Each is a one-shot
// command, so the device clears it (sets it to null) once handled.
void onMessage(char *topic, byte *payload, unsigned int len) {
  JsonDocument d;
  if (deserializeJson(d, payload, len)) return;
  // Only the first shadow read after power-on holds commands from while the device was off. After a Wi-Fi
  // blip the same read holds commands sent in the gap (a vent press, another room's alert): act on those.
  static bool firstSync = true;
  bool boot = strstr(topic, "/get/accepted") && firstSync;
  if (strstr(topic, "/get/accepted")) firstSync = false;
  JsonObject s = boot ? d["state"]["desired"].as<JsonObject>() : d["state"].as<JsonObject>();  // delta carries the changed desired keys
  if (s.isNull()) return;
  JsonDocument reply;
  JsonObject desired = reply["state"]["desired"].to<JsonObject>();
  for (JsonPair kv : s) {
    const char *k = kv.key().c_str();
    if (kv.value().isNull()) continue;
    desired[k] = nullptr;
    if (boot) continue;  // left over from while the device was off: clear, don't act
    if (!strcmp(k, "vent")) manualVentUntil = millis() + MANUAL_VENT_MS;
    else if (!strcmp(k, "fan")) manualFanUntil = millis() + MANUAL_VENT_MS;
    else if (!strcmp(k, "heater")) room.restoreHeater();
    else if (!strcmp(k, "selftest")) startTest();
    else if (!strcmp(k, "announce")) announceLeft = 3;
  }
  if (desired.size() == 0) return;
  String body;
  serializeJson(reply, body);
  mqtt.publish((SHADOW + "/update").c_str(), body.c_str());
  publishNow = true;
}

void keepMqtt(uint32_t now) {
  if (!strlen(DEVICE_CERT) || WiFi.status() != WL_CONNECTED) return;
  if (mqtt.connected()) return void(mqtt.loop());
  static uint32_t lastTry = 0;
  if (lastTry && now - lastTry < 15000) return;
  // ponytail: a failed connect still blocks up to ~5 s (timeouts set in setup); move MQTT to its own task if it bites
  bool ok = mqtt.connect(THING_NAME);
  lastTry = millis();  // measured after the attempt, so a slow failure can't make the loop retry back to back
  if (!ok) return;
  mqtt.subscribe((SHADOW + "/update/delta").c_str());
  mqtt.subscribe((SHADOW + "/get/accepted").c_str());
  mqtt.publish((SHADOW + "/get").c_str(), "");
  publishNow = true;
}

// ---------- main

void setup() {
  Serial.begin(115200);
  Serial2.begin(9600, SERIAL_8N1, PIN_CO_RX, PIN_CO_TX);
  for (int pin : {PIN_DOOR, PIN_VENT_REED, PIN_BUTTON}) pinMode(pin, INPUT_PULLUP);
  for (int pin : {PIN_FAN, PIN_HEATER, PIN_BUZZER}) pinMode(pin, OUTPUT);
  prefs.begin("ag");
  room.heaterCut = prefs.getBool("heaterCut", false);
  setRelay(PIN_FAN, false);
  setRelay(PIN_HEATER, !room.heaterCut);
  vent.attach(PIN_SERVO);
  vent.write(SERVO_CLOSED);
  led.begin();
  analogReadResolution(12);

  if (!LittleFS.begin()) Serial.println("LittleFS missing: voice clips not uploaded (pio run -t uploadfs)");
  out = new AudioOutputI2S();
  out->SetPinout(PIN_I2S_BCLK, PIN_I2S_LRC, PIN_I2S_DIN);
  out->SetGain(AUDIO_GAIN);
  mp3 = new AudioGeneratorMP3();

  net.setHandshakeTimeout(5);
  net.setCACert(AWS_ROOT_CA);
  net.setCertificate(DEVICE_CERT);
  net.setPrivateKey(DEVICE_KEY);
  mqtt.setServer(MQTT_HOST, 8883);
  mqtt.setBufferSize(2048);
  mqtt.setSocketTimeout(5);
  mqtt.setCallback(onMessage);

  // Non-blocking: with no saved network the setup page stays open while the room is still protected.
  wm.setConfigPortalBlocking(false);
  wm.autoConnect(SETUP_AP);
}

void loop() {
  uint32_t now = millis();
  if (!warmedUp && now >= WARMUP_MS) warmedUp = true;
  readCo();
  // A warming sensor is trusted only for a high reading: a reboot mid-alarm must not leave the room unguarded.
  bool trusted = coReady(now) || (frameFresh(now) && ppm >= ACT_PPM);
  if (trusted && room.update(ppm, now)) {
    publishNow = true;
    if (room.level == WATCH) play("/watch.mp3");
  }
  if (bedtime.update(doorClosed(), angithiLit(), now) && room.level == SAFE) play("/bedtime.mp3");
  readButton(now);
  runTest(now);
  applyOutputs(now);
  static bool savedCut = room.heaterCut;
  if (room.heaterCut != savedCut) prefs.putBool("heaterCut", savedCut = room.heaterCut);
  sound(now);
  showLed(now);

  wm.process();
  keepMqtt(now);
  if (mqtt.connected() && (publishNow || now - lastPublish >= TELEMETRY_MS)) {
    publishTelemetry(now);
    lastPublish = now;
    publishNow = false;
  }
}
