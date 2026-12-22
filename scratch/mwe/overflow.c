// Plan 1.4 example. Expected: sat (a + b overflows for a = b = 0x40000000).
// Run with sea's --with-arith-overflow. Without it, seapp lowers the
// llvm.*.with.overflow intrinsics that Clang makes of the builtins, and the
// front end discharges the assertions.
// Flags: --with-arith-overflow
#include "seahorn/seahorn.h"
extern int nd_int(void);
extern unsigned nd_uint(void);

int main(void) {
  int a = nd_int(), b = nd_int(), r;
  unsigned c = nd_uint(), d = nd_uint(), p;
  assume(a > 0 && b > 0);
  assume(c < 0x10000 && d < 0x10000);
  sassert(!__builtin_umul_overflow(c, d, &p));   // always holds
  sassert(!__builtin_sadd_overflow(a, b, &r));   // fails
  return 0;
}
