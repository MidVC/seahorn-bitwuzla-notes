// Plan 3.4 example: a safe program whose interpolants generalize a bound.
// x starts below 10 and grows by at most 3, at most 3 times, so x < 30 at
// the end. With --log=bmc_itp, Bitwuzla's sequence says, after the assume,
// that x < 16 is enough (as bit tests: x[31:4] = 0).
// Expected: unsat.
#include "seahorn/seahorn.h"
extern unsigned nd_uint(void);

int main(void) {
  unsigned n = nd_uint();
  assume(n < 4);
  unsigned x = nd_uint();
  assume(x < 10);
  for (unsigned i = 0; i < n; i++)
    x += nd_uint() % 4;
  sassert(x < 30);
  return 0;
}
