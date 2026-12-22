#include <stdint.h>
extern int nd(void);
extern void __VERIFIER_error(void);
extern void __VERIFIER_assume(int);
#define assert(x) if (!(x)) __VERIFIER_error()
int main(void) {
  char *a = __builtin_alloca(16);
  int i = 0;
  for (;;) {
    /* each pass allocates 16 bytes right below the last allocation */
    char *b = __builtin_alloca(16);
    __VERIFIER_assume((uintptr_t)a - (uintptr_t)b == 16u * (unsigned)(i + 1));
    if (nd()) break;
    i++;
  }
  assert(i < 2);   /* fails after three passes */
  return 0;
}
