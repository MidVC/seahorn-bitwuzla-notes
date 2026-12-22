// Plan 1.6 example: mem.c with i != j, so the two stores cannot collide.
// Expected: unsat
#include "seahorn/seahorn.h"
extern int nd_int(void);
int g[4];

int main(void) {
  int i = nd_int(), j = nd_int();
  assume(i >= 0 && i < 4 && j >= 0 && j < 4 && i != j);
  g[i] = 1;
  g[j] = 2;
  sassert(g[i] == 1);
  return 0;
}
