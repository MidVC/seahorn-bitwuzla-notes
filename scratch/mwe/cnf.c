// Plan 3.5 example: a formula that bit-blasting has to solve. 1000003 is
// prime, and x * y cannot wrap around (both are below 2^16), so no x, y > 1
// multiply to it. With --horn-bw-write-cnf=FILE, Bitwuzla's CNF of the
// whole formula (bit-vectors only) goes to FILE; z3 -dimacs FILE agrees.
// Expected: unsat.
#include "seahorn/seahorn.h"
extern unsigned nd_uint(void);

int main(void) {
  unsigned x = nd_uint(), y = nd_uint();
  assume(x > 1 && y > 1 && x < 65536 && y < 65536);
  sassert(x * y != 1000003u);
  return 0;
}
