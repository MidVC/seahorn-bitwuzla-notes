// Plan 3.8 example: incremental BMC keeps the loop and checks one bound at a
// time in one solver. The assertion fails on the 3rd run of the body, so
// stderr says "incremental BMC: sat at bound 3".
// Command: bpf-inc --horn-bmc-inc-bound=8
// Expected: sat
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
