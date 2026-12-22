// Plan 3.8 hand case: two loops one after the other; refused (unknown).
#include "seahorn/seahorn.h"
extern int nd_int(void);
int main(void) {
  int x = 0, y = 0;
  while (nd_int()) x += 1;
  while (nd_int()) y += 2;
  sassert(x != 2 || y != 4);
  return 0;
}
