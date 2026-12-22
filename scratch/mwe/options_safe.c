// Plan 3.1 example: options.c with x even, so the product is even and
// cannot be 1879167733. Expected: unsat.
// Flags: --horn-bw-opt=bv-solver=preprop --horn-bw-opt=abstraction-bv-size=3 --horn-bw-opt=rewrite-level=1
#include "seahorn/seahorn.h"
extern unsigned nd_uint(void);

int main(void) {
  unsigned x = nd_uint(), y = nd_uint();
  assume(x > 1 && y > 1 && x < 0x10000 && y < 0x10000 && x % 2 == 0);
  sassert(x * y != 1879167733u);   // holds
  return 0;
}
