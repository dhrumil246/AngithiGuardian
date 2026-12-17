#pragma once
// Room alarm logic with no Arduino calls, so it is tested on a laptop (test/logic_test.cpp).
// Levels mirror backend/src/common.py and web/src/levels.ts: change all three together.
#include <stdint.h>

namespace ag {

constexpr float WATCH_PPM = 35, ACT_PPM = 70, CALL_PPM = 150;
constexpr float CLEAR_PPM = 20;                      // below this the air counts as clear
constexpr uint32_t CLEAR_HOLD_MS = 5UL * 60 * 1000;  // clear this long before the vent closes
constexpr uint32_t FALL_HOLD_MS = 2UL * 60 * 1000;   // a lower level must hold this long to step down
constexpr uint32_t SNOOZE_MS = 5UL * 60 * 1000;      // "I'm awake" silences the alarm this long
constexpr uint32_t BEDTIME_HOLD_MS = 60UL * 1000;    // door closed with the angithi lit this long

enum Level : uint8_t { SAFE, WATCH, ACT, DANGER };
enum Sound : uint8_t { QUIET, WAKE, SIREN };

inline Level levelFromPpm(float ppm) {
  return ppm >= CALL_PPM ? DANGER : ppm >= ACT_PPM ? ACT : ppm >= WATCH_PPM ? WATCH : SAFE;
}

// ZE07-CO in its default mode sends 9 bytes a second:
// FF 04 03 01 HH LL RH RL CS, ppm = (HH*256 + LL) * 0.1, CS = (~sum of bytes 1 to 7) + 1.
inline bool parseZe07(const uint8_t f[9], float &ppm) {
  if (f[0] != 0xFF || f[1] != 0x04) return false;
  uint8_t sum = 0;
  for (int i = 1; i < 8; i++) sum += f[i];
  if (uint8_t(~sum + 1) != f[8]) return false;
  ppm = ((f[4] << 8) | f[5]) * 0.1f;
  return true;
}

inline bool reached(uint32_t now, uint32_t since, uint32_t hold) { return now - since >= hold; }  // millis() wrap safe

struct Room {
  Level level = SAFE;      // rises at once, steps down only after FALL_HOLD_MS
  bool ventOpen = false;   // opened by CO, closed after CLEAR_HOLD_MS of clear air
  bool heaterCut = false;  // stays cut after an alarm until the family admin restores it from the app (or a reboot)
  bool awake = false;      // "I'm awake" pressed during this alarm
  bool lowering = false, clearing = false;
  uint32_t lowerSince = 0, clearSince = 0, snoozeUntil = 0;

  // Returns true when the level rose (the caller plays that level's voice line).
  bool update(float ppm, uint32_t now) {
    Level seen = levelFromPpm(ppm);
    bool rose = seen > level;
    if (rose) {
      level = seen;
      lowering = false;
    } else if (seen < level) {
      if (!lowering) lowering = true, lowerSince = now;
      else if (reached(now, lowerSince, FALL_HOLD_MS)) level = seen, lowering = false;
    } else {
      lowering = false;
    }
    if (level >= ACT) ventOpen = heaterCut = true;
    if (ppm < CLEAR_PPM) {
      if (!clearing) clearing = true, clearSince = now;
      else if (reached(now, clearSince, CLEAR_HOLD_MS)) ventOpen = false;
    } else {
      clearing = false;
    }
    if (level == SAFE) awake = false;
    return rose;
  }

  // The admin's "heater back on": refused while CO is still at Act or above.
  bool restoreHeater() {
    if (level >= ACT) return false;
    heaterCut = false;
    return true;
  }

  void pressAwake(uint32_t now) {
    if (level < ACT) return;
    awake = true;
    snoozeUntil = now + SNOOZE_MS;
  }

  Sound sound(uint32_t now) const {
    if (level < ACT || (awake && int32_t(snoozeUntil - now) > 0)) return QUIET;
    return level == DANGER ? SIREN : WAKE;
  }
};

// True once an evening: door closed with the angithi lit for BEDTIME_HOLD_MS. Re-arms when the angithi goes out.
struct Bedtime {
  bool risky = false, played = false;
  uint32_t since = 0;
  bool update(bool doorClosed, bool lit, uint32_t now) {
    if (!lit) played = false;
    if (!lit || !doorClosed) return risky = false;
    if (!risky) {
      risky = true;
      since = now;
      return false;
    }
    if (played || !reached(now, since, BEDTIME_HOLD_MS)) return false;
    return played = true;
  }
};

}  // namespace ag
