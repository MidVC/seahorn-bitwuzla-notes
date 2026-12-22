// Plan 3.8 hand case: no loop, safe (unsat for every bound).
#include "seahorn/seahorn.h"
extern unsigned nd_uint(void);
int main(void) {
  unsigned x = nd_uint();
  assume(x > 5 && x < 7);
  sassert(x == 6);
  return 0;
}
