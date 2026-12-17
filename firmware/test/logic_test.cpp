// Run on a laptop: c++ -std=c++17 -I src test/logic_test.cpp -o test/logic_test && test/logic_test
#include <assert.h>
#include <stdio.h>
#include "logic.h"
using namespace ag;

int main() {
  assert(levelFromPpm(34.9f) == SAFE && levelFromPpm(35) == WATCH && levelFromPpm(70) == ACT && levelFromPpm(150) == DANGER);

  uint8_t f[9] = {0xFF, 0x04, 0x03, 0x01, 0x01, 0x9A, 0x13, 0x88, 0};  // 0x019A = 410 -> 41.0 ppm
  uint8_t sum = 0;
  for (int i = 1; i < 8; i++) sum += f[i];
  f[8] = uint8_t(~sum + 1);
  float ppm = 0;
  assert(parseZe07(f, ppm) && ppm > 40.9f && ppm < 41.1f);
  f[8] ^= 1;
  assert(!parseZe07(f, ppm));  // bad checksum

  Room r;
  const uint32_t MIN = 60000;
  assert(!r.update(10, 0) && r.sound(0) == QUIET);
  assert(r.update(80, 1000) && r.level == ACT && r.ventOpen && r.heaterCut && r.sound(1000) == WAKE);
  r.pressAwake(2000);
  assert(r.awake && r.sound(3000) == QUIET && r.sound(2000 + 5 * MIN) == WAKE);  // snooze ends
  assert(r.update(200, 3000) && r.level == DANGER && r.sound(4000) == QUIET);  // still snoozed
  r.update(50, 10000);
  assert(r.level == DANGER);  // a dip does not step down at once
  r.update(50, 10000 + 2 * MIN);
  assert(r.level == WATCH && r.ventOpen);  // vent stays open until the air is clear
  r.update(5, 20000 + 2 * MIN);
  r.update(5, 20000 + 4 * MIN);
  assert(r.level == SAFE && r.ventOpen && !r.awake);
  r.update(5, 20000 + 7 * MIN);
  assert(!r.ventOpen && r.heaterCut);  // clear for 5 min: vent closes, heater waits for the admin
  assert(r.restoreHeater() && !r.heaterCut);
  r.update(80, 0);
  assert(!r.restoreHeater() && r.heaterCut);  // never during an alarm
  r.update(80, 0xFFFFF000u);  // millis() wraps without false holds
  assert(r.ventOpen);

  Bedtime b;
  assert(!b.update(true, true, 0) && !b.update(true, true, 59000));
  assert(b.update(true, true, 60000) && !b.update(true, true, 120000));  // once
  assert(!b.update(false, true, 130000) && !b.update(true, true, 140000));  // door opened, still played tonight
  b.update(true, false, 150000);  // angithi out re-arms
  assert(!b.update(true, true, 160000) && b.update(true, true, 220000));

  puts("logic ok");
}
