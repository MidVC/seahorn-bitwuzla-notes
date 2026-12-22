// Plan 3.2 hand input: a safe program that local search cannot prove safe.
// 65521 is prime, so no x, y in (1, 65536) have x * y == 65521: unsat. The
// default smt-bw (bit-blasting) proves it; bv-solver=prop answers unknown.
#include "seahorn/seahorn.h"
extern unsigned nd_uint(void);

int main(void) {
  unsigned x = nd_uint(), y = nd_uint();
  assume(x > 1 && y > 1 && x < 0x10000 && y < 0x10000);
  sassert(x * y != 65521u);
  return 0;
}
