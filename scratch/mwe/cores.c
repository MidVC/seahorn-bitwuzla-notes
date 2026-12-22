// Plan 3.3 example: a safe program. With --log=bmc_core, smt-bw also prints
// the constraints behind unsat (a core of assertions): x > 10 and x = 5
// (the failed check), but not y > 0, which safety does not need. Checked
// 2026-12-16: 2 of the formula's 8 constraints, as the z3 engine's core.
// Expected: unsat (x > 10, so x != 5).
// Flags: --log=bmc_core
#include "seahorn/seahorn.h"
extern int nd_int(void);

int main(void) {
  int x = nd_int(), y = nd_int();
  assume(x > 10);
  assume(y > 0);
  sassert(x != 5);
  return 0;
}
