// Plan 3.8 hand case: the assertion fails on the 3rd run of the body, so
// incremental BMC answers sat at bound 3 (the loop head visited 3 times).
#include "seahorn/seahorn.h"
extern int nd_int(void);
int main(void) {
  int x = 0;
  while (nd_int()) {
    x += 3;
    sassert(x != 9);
  }
  return 0;
}
