// Plan 3.3 example: a safe program whose core is hard to get. Bitwuzla
// answers unsat at once by substituting b for a; with cores on (asked for by
// --log=bmc_core) it cannot substitute, and must show a*c == c*b on two
// 32-bit multipliers, which it did not finish in 60 s (2026-12-16). So the
// check with cores on has a limit (--horn-bmc-core-timeout, 60 s by
// default): when it runs out there is no core, and the answer stays unsat.
// Found by the step's fresh review.
// Expected: unsat (a == b, so a*c == c*b).
#include "seahorn/seahorn.h"
extern unsigned nd_uint(void);
int main(void) {
  unsigned a = nd_uint(), b = nd_uint(), c = nd_uint();
  assume(a == b);
  sassert(a * c == c * b);
  return 0;
}
