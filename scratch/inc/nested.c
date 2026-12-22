// Plan 3.8 hand case: nested loops; refused (unknown).
#include "seahorn/seahorn.h"
extern int nd_int(void);
int main(void) {
  int x = 0;
  while (nd_int()) {
    while (nd_int()) x += 1;
    x += 5;
  }
  sassert(x != 7);
  return 0;
}
