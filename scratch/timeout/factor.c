// Plan 2.2: a check no solver finishes quickly. x * y is the product of two
// random 32-bit primes (2588305541 * 3954011107), so the error is reachable
// (sat), but finding x and y means factoring it. Used with
// --horn-bmc-solver-timeout: the answer must be unknown, at the limit.
#include "seahorn/seahorn.h"
extern unsigned nd_uint(void);

int main(void) {
  unsigned x = nd_uint(), y = nd_uint();
  assume(x > 1 && y > 1);
  unsigned long long p = (unsigned long long)x * (unsigned long long)y;
  sassert(p != 10234188857423643887ULL);
  return 0;
}
