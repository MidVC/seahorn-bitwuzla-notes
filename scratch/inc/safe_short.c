// Plan 3.8 hand case: safe, and the loop runs at most 3 times, so the head
// cannot be visited again after a few bounds: unsat for every bound.
#include "seahorn/seahorn.h"
extern unsigned nd_uint(void);
extern int nd_int(void);
int main(void) {
  unsigned n = nd_uint();
  assume(n <= 3);
  unsigned x = 0;
  for (unsigned i = 0; i < n; i++) {
    int d = nd_int();
    assume(d >= 0 && d <= 1);
    x += d;
  }
  sassert(x <= 3);
  return 0;
}
