#include "VentDemo/vent.h"
#include <assert.h>

int main() {
  Vent v;
  assert(v.pulse(0) == 0);
  assert(!v.begin(Vent::Idle, 0));
  assert(v.begin(Vent::Test, 0));
  assert(!v.begin(Vent::Drill, 100));
  for (unsigned t = 0; t < 4500; ++t) {
    const int pulse = v.pulse(t);
    assert(1500 <= pulse && pulse <= 1750);
    if (t <= 1000 || t >= 4000) assert(pulse == 1500);
    if (t >= 2000 && t <= 3000) assert(pulse == 1750);
  }
  assert(v.pulse(4500) == 0);
  const uint32_t start = UINT32_MAX - 500;
  assert(v.begin(Vent::Drill, start));
  assert(v.pulse(start + 3999) == 1500);
  assert(v.pulse(start + 4500) == 1625);
  assert(v.pulse(start + 5000) == 1750);
  assert(v.pulse(start + 6000) == 0);
  assert(v.pulse(start + 12000) == 0);
  assert(v.begin(Vent::Center, 0));
  assert(v.pulse(899) == 1500 && v.pulse(900) == 0);
  assert(v.begin(Vent::Drill, 1000));
  v.mode = Vent::Idle;
  assert(v.pulse(6000) == 0);
}
