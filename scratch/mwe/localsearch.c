// Plan 3.2 example: local search alone (bv-solver=prop, with the budget the
// adapter gives it) finds this bug.
// Expected: sat (x = 3270480278: x * 0x9E3779B1 + 12345 == 0xDEADBEEF mod 2^32;
// found by the early review of plan 3.2).
// Flags: --horn-bw-opt=bv-solver=prop
#include "seahorn/seahorn.h"
extern unsigned nd_uint(void);

int main(void) {
  unsigned x = nd_uint();
  sassert(x * 0x9E3779B1u + 12345u != 0xDEADBEEFu);
  return 0;
}
