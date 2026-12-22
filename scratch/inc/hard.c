// Plan 3.8 hand case: every run of the body asks to factor a 64-bit
// semiprime (2654435761 * 4000000007); under a 2 s limit: unknown.
#include "seahorn/seahorn.h"
#include <stdint.h>
extern int nd_int(void);
extern uint64_t nd_u64(void);
int main(void) {
  uint64_t n = 0;
  while (nd_int()) {
    uint64_t a = nd_u64(), b = nd_u64();
    assume(a > 1 && b > 1 && a < 4294967296ULL && b < 4294967296ULL);
    n = a * b;
    sassert(n != 10617743062581050327ULL);
  }
  return 0;
}
