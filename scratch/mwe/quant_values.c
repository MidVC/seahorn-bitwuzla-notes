// Plan 3.6 example: lambda memory written on one branch meets the unchanged
// memory at a join (a PHI), so Bitwuzla gets a forall. The error is reached
// only with particular inputs (c > 100, j == i and k == 1234), so the
// counterexample's values must be right for the harness to reach it.
// (Storing k itself made smt-z3 answer unknown.)
// Expected: sat.
// Flags: --horn-bv2-lambdas
#include "seahorn/seahorn.h"
extern int nd_int(void);
int g[8];

int main(void) {
  int c = nd_int(), i = nd_int(), j = nd_int(), k = nd_int();
  assume(i >= 0 && i < 8 && j >= 0 && j < 8);
  g[i] = 1;
  if (c > 100)
    g[j] = 2;
  sassert(g[i] == 1 || k != 1234);
  return 0;
}
