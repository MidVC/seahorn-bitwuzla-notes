#include "seahorn/seahorn.h"
extern int nd(void);
extern void sea_tracking_on(void);
extern void sea_tracking_off(void);
extern bool sea_is_modified(char *);
int main(void) {
  char buf[4];
  sea_tracking_on();
  int i = 0;
  /* buf is written from the second pass through the loop body on */
  while (nd()) { if (i > 0) buf[i & 3] = (char)i; i++; }
  /* the exit path turns tracking off; opsem keeps that flag outside the store */
  sea_tracking_off();
  sassert(!sea_is_modified(buf));
  return 0;
}
