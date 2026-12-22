// Plan 3.1 example: Bitwuzla's engine options, given with --horn-bw-opt.
// Expected: sat (x = 48541, y = 38713). The options change how Bitwuzla
// works (local search first, abstraction of narrow multiplications, less
// rewriting), never the answer; smt-z3 ignores them.
// Flags: --horn-bw-opt=bv-solver=preprop --horn-bw-opt=abstraction-bv-size=3 --horn-bw-opt=rewrite-level=1
#include "seahorn/seahorn.h"
extern unsigned nd_uint(void);

int main(void) {
  unsigned x = nd_uint(), y = nd_uint();
  assume(x > 1 && y > 1 && x < 0x10000 && y < 0x10000);
  sassert(x * y != 1879167733u);   // fails: 48541 * 38713
  return 0;
}
