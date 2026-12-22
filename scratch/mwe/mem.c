// Plan 1.6 example, from the 2026-10-23 guide. Expected: sat (when i == j,
// the second store overwrites the first).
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
