// Plan 1.4 example. Expected: unsat. Uses /, %, << and >> on nondet values.
// The properties follow from the assumed ranges, which the optimizer cannot
// see. Still, it rewrites % next to / and the left shift: udiv, sdiv, mul,
// sub, add, lshr and ashr reach the formula, urem, srem and shl do not
// (checked 2026-11-10 in the final bitcode).
#include "seahorn/seahorn.h"
extern unsigned nd_uint(void);
extern int nd_int(void);

int main(void) {
  unsigned x = nd_uint(), y = nd_uint(), s = nd_uint();
  int z = nd_int();
  assume(x < 1000 && y > 0 && y < 10 && s < 8 && z > -100 && z < 100);
  sassert(x / y < 1000);
  sassert(x % y < 10);
  sassert((x << s) >> s == x);
  sassert(z / (int)y > -100);
  sassert(z % (int)y > -10);
  sassert(z >> s > -100);
  return 0;
}
