#include <stdint.h>
extern int nd(void);
extern void __VERIFIER_error(void);
int main(void) {
  char *a = __builtin_alloca(16);
  int i = 0;
  while (nd()) { i++; }
  char *b = __builtin_alloca(16);
  /* the exit path allocates b right below a: 16 bytes apart */
  if (i >= 1 && (uintptr_t)a - (uintptr_t)b == 16) __VERIFIER_error();
  return 0;
}
