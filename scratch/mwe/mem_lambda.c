// Plan 1.7 example: mem.c in the lambda memory model. Expected: sat (when
// i == j, the second store overwrites the first).
// Flags: --horn-bv2-lambdas
#include "seahorn/seahorn.h"
extern int nd_int(void);
int g[4];

int main(void) {
  int i = nd_int(), j = nd_int();
  assume(i >= 0 && i < 4 && j >= 0 && j < 4);
  g[i] = 1;
  g[j] = 2;
  sassert(g[i] == 1);
  return 0;
}
