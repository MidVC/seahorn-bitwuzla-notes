// Plan 1.3 example. Expected: sat (checked with smt-z3 at 7db2c77b). The
// optimizer turns y > x into x != 0xffffffff, so no addition reaches the
// formula.
#include "seahorn/seahorn.h"
extern unsigned nd_uint(void);

int main(void) {
  unsigned x = nd_uint();
  assume(x > 0);
  unsigned y = x + 1;
  sassert(y > x);
  return 0;
}
