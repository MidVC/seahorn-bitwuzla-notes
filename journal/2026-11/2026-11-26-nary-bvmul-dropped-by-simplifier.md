# SeaHorn's simplifier drops factors of n-ary `bvmul`/`bvxor` (filed seahorn#622)

Build: `~/builds/seahorn/build`, SeaHorn `bitwuzla-support` @ `7ec7748f`,
release (`NDEBUG`), `WITH_CLAM=OFF`, no Yices, Z3 5.1.0 (Homebrew),
Bitwuzla 0.9.1, LLVM 18.1.8. The files involved (`ExprToZ.def`,
`ExprToZ.cc`, `ZToExprNoRec.cc`, `EZ3.hh`, `Z3.hh`, `BvOpSem2.cc`) are
identical to upstream `dev18` @ `1f575106`. Line numbers below are at
`1f575106`. Older notes cite Bool `xor` at `ExprToZ.def:41`; it is at `:45`
now.

Reported upstream: https://github.com/seahorn/seahorn/issues/622 (no earlier
issue matched; searched for bvmul, bvxor, ExprToZ, n-ary, simplify,
horn-bv2-simplify, multiplication, xor).

## The answer is wrong, with every solver

[OBS 2026-11-26] Two safe programs, sources below. Only
`--horn-bv2-simplify` changes between the columns:

| run | `=false` | `=true` |
|---|---|---|
| `mul3.c`, `sea bpf -m64 --bmc=opsem` (solver `z3`) | unsat | sat |
| `mul3.c`, same with `--horn-bmc-solver=smt-z3` | unsat | sat |
| `mul3.c`, same with `--horn-bmc-solver=smt-bw` | unsat | sat |
| `mul3.c`, the options of `vcc.yaml` (no `-S`, `keep-temps`) | unsat | sat |
| `xor3.c`, the `z3`, `smt-z3` and `vcc.yaml` runs | unsat | sat |

`sea yama` could not run the profile itself (no PyYAML), so the options
were given on the command line. Plain `sea bpf` without `--bmc` answers
`sat` on both programs in both columns. It uses the Horn encoding with
integer semantics, which over-approximates `*` and `^`, so that answer is
unrelated to this bug.

```c
/* mul3.c */                          /* xor3.c */
int x = nd(), y = nd(), z = nd();     int x = nd(), y = nd(), z = nd();
assume(z == 0);                       assume(x == y); assume(z == 1);
int p = x * y * z;                    int p = x ^ y ^ z;
sassert(p == 0);                      sassert(p == 1);
```

[OBS 2026-11-26] `--log=opsem.verbose` (mul3, `=true`) shows where the
factor goes. The final bitcode has `%5 = mul nsw i32 %4, %2`, as expected.
```
W: bvmul(main@%_0_0, main@%_1_0, main@%_2_0)     <- %5, flattened by Z3
W: (bvmul(main@%_0_0, main@%_1_0)=(0:bv(32)))    <- %6 = (%5 == 0), z gone
```

## Why

[FACT] The path:
1. `--horn-bv2-simplify` makes `write()` simplify every register value
   (`BvOpSem2.cc:2966-2968`).
2. Z3 flattens `(bvmul (bvmul x y) z)`.
3. `ZToExprNoRec` rebuilds it as one 3-argument `BMUL`
   (`ZToExprNoRec.cc:556-557`; `BXOR` at `:618-619`).
4. The next simplification marshals it through `ExprToZ`, which keeps
   `zargs[0]` and `zargs[1]` only (`ExprToZ.def:220-221`, `BXOR` at
   `:250-251`). The simplifier and every solver share this marshal:
   `EZ3 = ZContext<ExprToZ, ZToExprNoRec>` (`EZ3.hh:9-11`).

[FACT] Z3 5.1.0's `simplify`:
- flattens `bvmul` and `bvxor` into 3-argument terms;
- turns `(bvsub (bvsub x y) z)` into `(bvadd x (bvmul #xff y) (bvmul #xff z))`;
- turns `(xor (xor a b) c)` into `(= (= a b) c)`.

Its parser rejects a 3-argument `bvsub`. So through the simplifier only
`BMUL` and `BXOR` reach the bug. `BSUB`, the divisions, the remainders,
`BNAND/BNOR/BXNOR` and Bool `XOR` would hit it only if other code built
them n-ary.

[OBS 2026-11-27] Why only `BMUL` and `BXOR`, though the type rules make 14
bit-vector operators n-ary (`ExprOpBv.hh:378-392`; the shifts are not)? "Nary" only means the
type checker accepts more arguments. Something must also build such a term:
- **SeaHorn code:** none. A grep of `lib/`, `include/` and `tools/` for
  `mknary<B…>` or a 3-argument `mk<B…>` of these operators finds only the
  Z3-to-Expr converters, which copy Z3's arity. Opsem's ALU builds every
  operator binary (e.g. `BvOpSem2Alu.cc:66-74`).
- **Z3 5.1.0:** `simplify` of a nested chain `(op (op x y) z)`, with and
  without `:flat false`:

  | operator | result | 3 args accepted? |
  |---|---|---|
  | `bvadd`, `bvor`, `bvmul`, `bvxor` | flattened | yes |
  | `bvand` | `bvnot(bvor …)`, n-ary `bvor` | yes |
  | `bvsub` | `bvadd` + `bvmul #xff` | no |
  | divisions, remainders, `bvsmod` | binary `_i` forms | no |
  | shifts | binary | no |
  | `bvnand`, `bvnor` | rewritten with `bvnot`/`bvor` | no |
  | `bvxnor` | `bvnot(bvxor …)` | yes |
  | Bool `xor` | nested `=` | yes |

- **SeaHorn's marshal** folds `BADD`, `BOR`, `BAND` and `BCONCAT`. That
  leaves `BMUL` and `BXOR`: flattened by Z3 and truncated by SeaHorn.

[OBS 2026-11-27] `:flat false` only reorders the arguments. So SeaHorn's
`:rewriter.flat false` (`BvOpSem2.cc:2858`) does not prevent the
flattening.

[OBS 2026-11-27] On the command line, Z3 turns `x - y*z` into
`(bvadd x (bvmul #xff y z))` and `-(y*z)` into `(bvmul #xff y z)`: 3-argument
products from two factors. Inside SeaHorn they stayed nested:
`bvadd(x, bvmul(-1, bvmul(y, z)))`. Tested with `sub_mul2.c` and
`neg_mul2.c` under the `z3`, `smt-z3` and `vcc.yaml` settings, with
simplification on and off: all `unsat`, which is right. Why the library
call differs from the CLI is not known.

[FACT] `share/seahorn/profiles/vcc.yaml:48`, `vcc-cex.yaml:52` and
`vcc-pcond.yaml:46` set `horn-bv2-simplify: true`. Four lit tests use the
flag too: `test/opsem/nham.1.ll`, `test/devirt/devirt_10.cpp` and two in
`test/opsem2`.

## What this means for our checks

Our reading: the formula check (`--horn-bw-check-encoding`) cannot see
this bug. The factor is gone before the formula reaches any solver, so
Bitwuzla and Z3 get the same wrong formula and agree. The check catches
only an n-ary term that reaches the solver intact. The 2953 `SAME` / 0
`DIFFERENT` on opsem/opsem2 therefore says nothing about whether the bug
struck on the test suites.

## Corrections

- [SUPERSEDED] `2026-10-30-step-1.4-bit-vector-operators.md`, "opsem never
  builds these with more than two arguments, or `smt-z3` would give wrong
  answers". It does build them (under `--horn-bv2-simplify`), and every
  solver then answers wrongly. Rejecting n-ary `BSUB` and the divisions in
  Bitwuzla is still harmless, since Z3 never returns those.
- [SUPERSEDED] `loose-ends/parked.md` said the two solvers would disagree,
  with Bitwuzla right, and that a `DIFFERENT` would show the bug. In the
  reproduced case they agree, and both are wrong.
- Why I was misled: we looked only at the solver's marshal and missed that
  opsem's simplifier goes through the same `ExprToZ`.

## Not checked

- Default flags: only `--horn-bv2-simplify-nonmem` is on, and it simplifies
  memset/memcpy lengths and the pointer sizes and offsets in
  `isDereferenceable`. Not tried.
- CI's Z3 4.8.9.
- Whether the four lit tests that use the flag are affected.
- The fix: fold `BMUL`, `BXOR` and Bool `XOR`; assert arity 2 for the
  rest. Not written or tried.
