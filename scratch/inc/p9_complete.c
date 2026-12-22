extern int nd(void);
extern void __VERIFIER_error(void);
extern void __VERIFIER_assume(int);
#define assert(x) if (!(x)) __VERIFIER_error()
int main(void) {
  int n = nd();
  __VERIFIER_assume(n >= 0 && n <= 3);   /* the loop head is visited at most 3 times */
  int x = 0;
  for (int i = 0; i < n; i++) x += nd() & 1;
  assert(x <= 3);                          /* never fails */
  return 0;
}
