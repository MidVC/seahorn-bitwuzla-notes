extern int nd(void);
extern void __VERIFIER_error(void);
#define assert(x) if (!(x)) __VERIFIER_error()
int main(void) {
  int i = 0;
  while (nd()) { if (nd()) i++; }
  assert(i != 3);
  return 0;
}
