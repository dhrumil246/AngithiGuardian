#pragma once
#include <stdint.h>

// Uno rehearsal only. Zero pulse requests an immediate PWM detach.
struct Vent {
  enum Mode { Idle, Test, Drill, Center };
  Mode mode = Idle;
  uint32_t start = 0;

  bool begin(Mode next, uint32_t now) {
    if (mode != Idle || next == Idle) return false;
    mode = next;
    start = now;
    return true;
  }

  int pulse(uint32_t now) {
    const uint32_t elapsed = now - start;
    if (mode == Idle) return 0;
    if (mode == Center) {
      if (elapsed < 900) return 1500;
    } else {
      // Start with the flap at the centre reference. Simulate Watch then Act.
      const uint32_t wait = mode == Drill ? 4000 : 1000;
      if (elapsed < wait) return 1500;
      const uint32_t t = elapsed - wait;
      if (t < 1000) return 1500 + int(t / 4);
      if (t < 2000) return 1750;
      if (mode == Test) {
        if (t < 3000) return 1750 - int((t - 2000) / 4);
        if (t < 3500) return 1500;
      }
    }
    mode = Idle;
    return 0;
  }
};
