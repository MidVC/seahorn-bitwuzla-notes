// Plan 2.2: factor.c's problem, stored in memory written on one branch, so
// in the lambda memory model the memory PHI is a forall for Bitwuzla, whose
// quantifier procedure ignores its own time limit (the adapter then checks
// in a child process). Sat, but hard.
// Flags: --horn-bv2-lambdas
#include "seahorn/seahorn.h"
extern unsigned nd_uint(void);
extern int nd_int(void);
unsigned long long g[4];

int main(void) {
  int c = nd_int(), i = nd_int(), j = nd_int();
  unsigned x = nd_uint(), y = nd_uint();
  assume(i >= 0 && i < 4 && j >= 0 && j < 4);
  assume(x > 1 && y > 1);
  g[i] = (unsigned long long)x * (unsigned long long)y;
  if (c)
    g[j] = 2;
  sassert(g[i] != 10234188857423643887ULL);
  return 0;
}
