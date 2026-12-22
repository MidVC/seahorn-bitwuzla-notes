// Plan 1.4 example. Expected: unsat.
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
  assume(a > -1000 && a < 1000 && b > -1000 && b < 1000);
  assume(c < 0x10000 && d < 0x10000);
  sassert(!__builtin_umul_overflow(c, d, &p));
  sassert(!__builtin_sadd_overflow(a, b, &r));
  sassert(!__builtin_smul_overflow(a, b, &r));
  return 0;
}
