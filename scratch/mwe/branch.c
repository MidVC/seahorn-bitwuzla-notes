// Plan 1.3 example. Expected: sat (checked with smt-z3 at 7db2c77b).
#include "seahorn/seahorn.h"
extern unsigned nd_uint(void);

int main(void) {
  unsigned x = nd_uint(), y = nd_uint();
  unsigned m;
  if (x > y) m = x - y; else m = y - x;
  sassert(m <= x || m <= y);
  sassert(m != 7 || x != 3);
  return 0;
}
