// Plan 3.5 hand-run input: cnf_hard.c with one factor stored to a global
// array at one nondeterministic index and read back at another that is
// assumed equal, so the compiler cannot fold the two together and the
// formula keeps an array (the default memory model). With a time limit, no
// CNF is kept. (Not in scratch/mwe: too slow.)
#include "seahorn/seahorn.h"
extern unsigned long nd_ulong(void);
extern unsigned nd_uint(void);

unsigned long buf[4];

int main(void) {
  unsigned i = nd_uint(), j = nd_uint();
  assume(i < 4 && j == i);
  unsigned long a = nd_ulong(), b = nd_ulong();
  assume(a > 1 && b > 1 && a < (1ul << 32) && b < (1ul << 32));
  buf[i] = a;
  sassert(buf[j] * b != 9223372036854775783ul);
  return 0;
}
