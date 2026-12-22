// Plan 3.8 hand case: no loop; incremental BMC does one check and answers
// as sea bpf does (sat).
#include "seahorn/seahorn.h"
extern unsigned nd_uint(void);
int main(void) {
  unsigned x = nd_uint();
  assume(x > 5);
  sassert(x != 7);
  return 0;
}
