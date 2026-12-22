// Plan 1.3 example. Expected: unsat (checked with smt-z3 at 7db2c77b). As in
// inc.c, no addition reaches the formula: it is x < 100 and x = 0xffffffff.
#include "seahorn/seahorn.h"
extern unsigned nd_uint(void);

int main(void) {
  unsigned x = nd_uint();
  assume(x < 100);
  unsigned y = x + 1;
  sassert(y > x);
  return 0;
}
