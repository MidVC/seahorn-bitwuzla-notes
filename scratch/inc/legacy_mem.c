// Plan 3.8 hand-run input (survivor test): plain mono BMC with the legacy
// opsem (no --horn-bv2), on a program whose answer depends on memory (a
// store and a load at a symbolic index cannot be promoted to registers).
// Safe: unsat. With memory untracked (PTR), the load is free: sat.
#include "seahorn/seahorn.h"
extern int nd_int(void);
int a[8];
int main(void) {
  int i = nd_int();
  assume(i >= 0 && i < 8);
  a[i] = 5;
  sassert(a[i] == 5);
  return 0;
}
