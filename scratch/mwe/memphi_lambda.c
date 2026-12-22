// Plan 1.7 example: memory written on one branch meets the unchanged memory
// at a join (a PHI), so in the lambda memory model the solver gets "memory =
// lambda", which Bitwuzla gets as a forall. Expected: sat (c and i == j).
// (A version with a store on both branches made smt-z3 answer unknown.)
// Flags: --horn-bv2-lambdas
// (Until plan 3.6 the smt-bw counterexample had no values: with a quantifier
// in the formula, the Bitwuzla model gave none. It has them since.)
#include "seahorn/seahorn.h"
extern int nd_int(void);
int g[4];

int main(void) {
  int c = nd_int(), i = nd_int(), j = nd_int();
  assume(i >= 0 && i < 4 && j >= 0 && j < 4);
  g[i] = 1;
  if (c)
    g[j] = 2;
  sassert(g[i] == 1);
  return 0;
}
