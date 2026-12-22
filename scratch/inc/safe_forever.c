// Plan 3.8 hand case: safe, and the loop can run any number of times, so
// the answer is unsat within K visits of the head (not for every bound).
#include "seahorn/seahorn.h"
extern int nd_int(void);
extern unsigned nd_uint(void);
int main(void) {
  unsigned x = 0;
  while (nd_int()) {
    unsigned y = nd_uint();
    assume(y < 10);
    x = y;
  }
  sassert(x < 10);
  return 0;
}
