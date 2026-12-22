// Plan 3.2 hand input: prime_safe.c with __VERIFIER_assert, so opsem's
// vacuity and assertion checks (--horn-bv2-vacuity-check) print report
// lines. The assume is satisfiable (vacuity passed, sat); the assertion
// holds (65521 is prime: assertion passed, unsat), which local search alone
// cannot prove (assertion failed (unknown)). The sassert gives BMC its
// error (as in random_programs.py's vacuity mode).
#include "seahorn/seahorn.h"
extern unsigned nd_uint(void);

int main(void) {
  unsigned x = nd_uint(), y = nd_uint();
  assume(x > 1 && y > 1 && x < 0x10000 && y < 0x10000);
  __VERIFIER_assert(x * y != 65521u);
  sassert(x * y != 65521u);
  return 0;
}
