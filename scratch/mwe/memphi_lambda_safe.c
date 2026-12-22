// Plan 1.7 example: memphi_lambda.c with i != j, so the branch cannot write
// g[i]. Expected: unsat
// Flags: --horn-bv2-lambdas
#include "seahorn/seahorn.h"
extern int nd_int(void);
int g[4];

int main(void) {
  int c = nd_int(), i = nd_int(), j = nd_int();
  assume(i >= 0 && i < 4 && j >= 0 && j < 4 && i != j);
  g[i] = 1;
  if (c)
    g[j] = 2;
  sassert(g[i] == 1);
  return 0;
}
