// Plan 3.5 hand-run input: 2^63 - 25 is prime and a * b cannot wrap (both
// below 2^32), so the assertion holds, but no solver shows it in seconds:
// run with a time limit. Bit-vectors only, so the CNF holds the whole
// formula even when the check runs out. (Not in scratch/mwe: too slow.)
#include "seahorn/seahorn.h"
extern unsigned long nd_ulong(void);

int main(void) {
  unsigned long a = nd_ulong(), b = nd_ulong();
  assume(a > 1 && b > 1 && a < (1ul << 32) && b < (1ul << 32));
  sassert(a * b != 9223372036854775783ul);
  return 0;
}
