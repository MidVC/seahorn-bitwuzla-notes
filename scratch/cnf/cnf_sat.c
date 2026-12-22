// Plan 3.5 hand-run input: as mwe/cnf.c, but 1022117 = 1009 * 1013, so the
// assertion can fail. Bit-vectors only. Expected: sat.
#include "seahorn/seahorn.h"
extern unsigned nd_uint(void);

int main(void) {
  unsigned x = nd_uint(), y = nd_uint();
  assume(x > 1 && y > 1 && x < 65536 && y < 65536);
  sassert(x * y != 1022117u);
  return 0;
}
