// Plan 3.8 hand case: the error is after the loop and needs two body runs
// (1 + 2), each reading a fresh input.
#include "seahorn/seahorn.h"
extern int nd_int(void);
extern int nd_int2(void);
int main(void) {
  int x = 0;
  while (nd_int()) {
    int d = nd_int2();
    assume(d >= 1 && d <= 2);
    x += d;
  }
  sassert(x != 3);
  return 0;
}
