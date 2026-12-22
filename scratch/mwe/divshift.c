// Plan 1.4 example. Expected: sat (x = 7 * y + 3 with y > 3, or x with high
// bits that << drops). Uses /, %, << and >> on nondet values, but the
// optimizer leaves only udiv, mul, add and lshr: x % y next to x / y becomes
// x - (x / y) * y, and the shift test a comparison (checked 2026-11-10 in
// the final bitcode). The unit tests and the fuzzer cover every operator.
#include "seahorn/seahorn.h"
extern unsigned nd_uint(void);

int main(void) {
  unsigned x = nd_uint(), y = nd_uint(), s = nd_uint();
  assume(y != 0 && s < 32);
  sassert(x / y != 7 || x % y != 3);
  sassert((x << s) >> s == x);
  return 0;
}
