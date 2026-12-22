# Open problems we can solve

**Updated December 20, 2026.** The [issue index](#github-issues) separates
the fixes in the draft PR from outstanding work. The original investigation
notes below include proposed fixes and rough size estimates.
- **Only problems the plan doesn't already cover.** Anything the plan has
  as a step, an open item or a bug report to file was removed.
- **Sizes** come from the notes where they have one. Otherwise:
  - small: about an hour;
  - medium: about a day;
  - large: several days.
- **Details** for entries marked *(parked)* are in the public notes,
  https://github.com/MidVC/seahorn-bitwuzla-notes, in
  `loose-ends/parked.md`.

Sections:
- A: the Bitwuzla backend (PR #618)
- B: SeaHorn's own code
- C: CI
- D: local experiments with public summaries in the notes tracker
- E: bugs in Z3, which we can only report
- F: bugs in Bitwuzla, which we can only report (added 2026-12-01)
- G: waiting on the user: actions and decisions, not issues (added
  2026-12-02)

---

## GitHub issues

### Implemented in [SeaHorn PR #618](https://github.com/seahorn/seahorn/pull/618)

Each report links to its implementation and regression check. The PR is
still a draft at `5665f07c`. The issue references do not close any reports.

| Issue | Change | Commit |
| --- | --- | --- |
| [#636](https://github.com/seahorn/seahorn/issues/636) | Reject invalid operand counts on binary operators | `9548f65d` |
| [#637](https://github.com/seahorn/seahorn/issues/637) | Preserve the expression behind an encoding failure | `9548f65d` |
| [#638](https://github.com/seahorn/seahorn/issues/638) | Check the Bitwuzla version without package metadata | `9548f65d` |
| [#639](https://github.com/seahorn/seahorn/issues/639) | Bound the cost of printing shared expressions | `959ea729` |
| [#640](https://github.com/seahorn/seahorn/issues/640) | Generate the same test inputs across standard libraries | `341ec455` |
| [#641](https://github.com/seahorn/seahorn/issues/641) | Test whether model restrictions expire with assumptions | `7ec7748f` |
| [#642](https://github.com/seahorn/seahorn/issues/642) | Require a solver reset after a check throws | `8e83574b` |
| [#643](https://github.com/seahorn/seahorn/issues/643) | Bound propagation-only search by default | `95567415` |
| [#644](https://github.com/seahorn/seahorn/issues/644) | Recover scalar values after quantified memory joins | `1f921f24` |
| [#645](https://github.com/seahorn/seahorn/issues/645) | Isolate Z3 5.1.0's timeout retry in the SeaHorn test | `0e1c21af` |
| [#646](https://github.com/seahorn/seahorn/issues/646) | Guard model values affected by narrow-index arrays | `38b63935` |

B1 was fixed upstream in [PR #623](https://github.com/seahorn/seahorn/pull/623).
Our PR references [#622](https://github.com/seahorn/seahorn/issues/622) for
the regression tests in `0547b859`. B2 was fixed independently in
[PR #620](https://github.com/seahorn/seahorn/pull/620).

### Outstanding work

The SeaHorn column tracks upstream reports. The notes column tracks work
on the branch, the experiments and the solver investigations. E and F
are research records in the notes repository. Filing with a solver project
requires a separate check of its current version and existing reports.

| Entry | Topic | SeaHorn | Notes |
| --- | --- | --- | --- |
| A1 | Translation validation | | [#8](https://github.com/MidVC/seahorn-bitwuzla-notes/issues/8) |
| A2 | CMake compatibility probe | | [#9](https://github.com/MidVC/seahorn-bitwuzla-notes/issues/9) |
| A3 | Option logging for dumps | | [#10](https://github.com/MidVC/seahorn-bitwuzla-notes/issues/10) |
| A4 | Inactive options | | [#11](https://github.com/MidVC/seahorn-bitwuzla-notes/issues/11) |
| A5 | Random n-ary products and XORs | | [#12](https://github.com/MidVC/seahorn-bitwuzla-notes/issues/12) |
| A6 | Vacuity warning | | [#13](https://github.com/MidVC/seahorn-bitwuzla-notes/issues/13) |
| A7 | Interaction of search budgets and timeouts | | [#14](https://github.com/MidVC/seahorn-bitwuzla-notes/issues/14) |
| B3 | Z3 5.1.0 simplification in `expr.neg` | [#631](https://github.com/seahorn/seahorn/issues/631) | |
| B4 | Unknown `--horn-*` option exits successfully | [#632](https://github.com/seahorn/seahorn/issues/632) | |
| B5 | Missing LLVM intrinsic handling | [#625](https://github.com/seahorn/seahorn/issues/625) | |
| B6 | Assembly barrier handling | [#627](https://github.com/seahorn/seahorn/issues/627) | |
| B7 and B13 | Symbolic-length `memcpy` in two memory models | [#628](https://github.com/seahorn/seahorn/issues/628) | |
| B8 | Declaration order and shadow-region ordering | [#633](https://github.com/seahorn/seahorn/issues/633) and [sea-dsa #198](https://github.com/seahorn/sea-dsa/issues/198) | |
| B9 | Branch on `undef` drops constraints | [#629](https://github.com/seahorn/seahorn/issues/629) | |
| B11 | Overflow checks removed | [#626](https://github.com/seahorn/seahorn/issues/626) | |
| B12 | Stack overflow after solving | [#630](https://github.com/seahorn/seahorn/issues/630) | |
| C1 | Signed multiplication overflow in the CI image | [#634](https://github.com/seahorn/seahorn/issues/634) | |
| C2 | Buildpack publishing and lookup errors | [#635](https://github.com/seahorn/seahorn/issues/635) | |
| D1 | Example instructions removed by optimization | | [#15](https://github.com/MidVC/seahorn-bitwuzla-notes/issues/15) |
| D2 | Memory accounting on macOS | | [#16](https://github.com/MidVC/seahorn-bitwuzla-notes/issues/16) |
| E1 | Z3 lambda equality | | [#1](https://github.com/MidVC/seahorn-bitwuzla-notes/issues/1) |
| E2 | Z3 model after an unscoped timeout | | [#2](https://github.com/MidVC/seahorn-bitwuzla-notes/issues/2) |
| F1 | Numeric option ranges | | [#3](https://github.com/MidVC/seahorn-bitwuzla-notes/issues/3) |
| F2 | Memory-limit conversion | | [#4](https://github.com/MidVC/seahorn-bitwuzla-notes/issues/4) |
| F3 | Resource limits during validation | | [#5](https://github.com/MidVC/seahorn-bitwuzla-notes/issues/5) |
| F4 | Solver reuse after an exception | | [#6](https://github.com/MidVC/seahorn-bitwuzla-notes/issues/6) |
| F5 | Possible lack of progress in local search | | [#7](https://github.com/MidVC/seahorn-bitwuzla-notes/issues/7) |

B10 is intentional behavior. The previous reports are
[#152](https://github.com/seahorn/seahorn/issues/152),
[#501](https://github.com/seahorn/seahorn/issues/501) and
[#541](https://github.com/seahorn/seahorn/issues/541).
Section G records project decisions and completed actions.

## A. The Bitwuzla backend (our code, PR seahorn/seahorn#618)

### A1. Formula check: three small gaps *(parked)*
**Problem:** in `--horn-bw-check-encoding` (a testing option):
- a Debug build aborts on same-width extensions, because SeaHorn's Z3
  encoder asserts `in_width < out_width` and ours accepts equal widths;
- a non-Bool assertion is logged `SAME` and then `NOT-ENCODED`, because the
  check runs before `assert_formula`;
- two constants with the same name and sort are left UNCHECKED: they are
  one constant for Z3 and two for Bitwuzla.

**Fix:**
- run the check after `assert_formula`;
- refuse same-width extensions in Debug builds;
- decide how to handle same-name constants.

*Size: ~1–2 hours.*

### A2. FindBitwuzla: a stronger configure check *(parked)*
**Problem:**
- **The link test is weak.** It throws nothing and runs before LLVM's
  flags. A reviewer found that a C++ runtime mismatch could pass it, after
  which every Bitwuzla exception aborts SeaHorn (not reproduced).
- **Any later version is accepted.** `find_package(Bitwuzla 0.9)` takes
  them all, though the workarounds were argued from 0.9.1.
- **Another `bitwuzla/` header** on the include path could shadow the right
  one (not seen).
- **`AUTO` detection** was never tried against a system-wide (Homebrew)
  install.

**Fix:**
- a test program that throws and catches `bitwuzla::Exception`
  (`check_cxx_source_runs`), run after the LLVM flags;
- pin 0.9.1, or rerun the fuzzer on an upgrade;
- check the include directories for another header;
- try a Homebrew install.

*Size: ~1 day.*

### A3. `--horn-bw-opt`: the formula dumps don't record the options *(found 2026-12-01)*
**Problem:** `-o FILE` and `--log=opsem.dump.incassert` write the formula
but not the Bitwuzla options it was checked with. An answer that depends on
an option (e.g. `unknown` from a memory limit or a local-search step limit)
does not come back when the dump is rerun.

**Fix:** write each setting at the top of the dump, as a `(set-option ...)`
line Bitwuzla reads, or as a comment if Z3 must read the file too. Check
that both solvers still read every dump.

*Size: small.*

### A4. `--horn-bw-opt`: settings that do nothing are accepted silently *(found 2026-12-01)*
**Problem:** these settings are valid for Bitwuzla, so they are accepted,
but here they change nothing:
- `pp-elim-bvudiv`: the pass is disabled in Bitwuzla 0.9.1's code
  (`src/preprocess/preprocessor.cpp:367`);
- `nthreads`: used by CryptoMiniSat only, and only CaDiCaL is built;
- `dbg-rw-node-thresh`, `dbg-pp-node-thresh`: debug builds only.

**Update, December 20.** Incremental BMC now checks under assumptions
in `--horn-bmc-inc-mode=assume`. Check the selected mode before warning
about `check-unsat-core`.

A user who sets `nthreads=8` gets no error and no speed-up.

**Fix:** a warning for each, once, when the command line is parsed. Keep
accepting them.

*Size: small.*

### A5. The fuzzer could now build n-ary `bvmul` and `bvxor` *(found 2026-12-01)*
**Problem:** the random-formula fuzzer builds n-ary operators only for
`bvand`, `bvor` and `bvadd`, because SeaHorn's Z3 encoder used to drop the
arguments of the others (B1). Upstream fixed that, so three-factor `bvmul`
and `bvxor` are not tested against Z3 by the fuzzer.

**Fix:** add `BMUL` and `BXOR` to the fuzzer's n-ary list; rerun it.

*Size: small.*

### A6. The no-limit warning gives advice the vacuity solver cannot follow *(found 2026-12-01)*
**Problem:** with local search and both step limits set to 0
(`--horn-bw-opt=bv-solver=prop --horn-bw-opt=prop-nprops=0
--horn-bw-opt=prop-nupdates=0`), the warning says to set a step limit "or a
time limit". But `--horn-bmc-solver-timeout` limits mono BMC's checks only;
the vacuity solver (`--horn-bv2-vacuity-solver=smt-bw`) never gets a time
limit, so its checks run forever. A review probe left such a `seahorn`
running.

**Fix:** say "or, for mono BMC, a time limit", or have the vacuity solver
refuse unlimited local search.

*Size: small.*

### A7. Local search alone: a time limit does not lift its step budget *(found 2026-12-01)*
**Problem:** with `--horn-bw-opt=bv-solver=prop`, each step limit not set
gets preprop's value (10000 propagations, 2000000 updates), so a check it
cannot decide ends `unknown` instead of never ending. But the budget stays
with `--horn-bmc-solver-timeout`, so "search for a minute" stops after a
fraction of a second. The budget is also too small for some bugs: the
32-bit factoring in `scratch/mwe/options.c` is found in 0.3 s with no
limit, and is `unknown` under the budget. Today the user must set both
limits to 0 and give a time limit. (A design choice, documented in the
header and the option's help; journal
`2026-12-01-step-3.2-local-search.md`, F3.)

**Fix:** when a time limit is set and neither step limit was given,
rebuild the instance at the next check without the budget, with the
assertions in their scopes (as `enableCores()` does). Mono BMC sets the
limit after building the solver (`BmcPass.cc:303-309`), so the rebuild
would happen once. It adds a code path to verify.

*Size: medium.*

---

## B. SeaHorn's own code (upstream bugs we can patch)

### B1. Z3 encoder drops arguments of n-ary operators *(filed: seahorn/seahorn#622, 2026-11-26; fixed upstream in `84714fbb`, 2026-11-29)*
**Status (2026-12-01):** fixed upstream by Arie Gurfinkel ("fold n-ary bvmul
and bvxor in the z3 and yices marshallers"), merged into our branch. The
issue is still open on GitHub. Nothing left to do here.

**Problem:**
- SeaHorn's Z3 marshal keeps only the first two arguments of `bvmul`,
  `bvxor`, `bvsub`, the divisions (`ExprToZ.def:220-257` at `dev18`
  `1f575106`), and Bool `xor` (`:45`).
- **Reproduced 2026-11-26.** Under `--horn-bv2-simplify` (set in
  `vcc.yaml`), opsem's simplifier itself drops the factor, because it
  goes through the same marshal. Two safe programs (`x*y*z`, `x^y^z`)
  answer `sat` with every solver, Bitwuzla included.
- Only `bvmul` and `bvxor` are reachable this way; Z3's simplifier never
  returns n-ary `bvsub`, divisions or Bool `xor`.

**Fix:** fold `bvmul`, `bvxor` and Bool `xor`; assert arity 2 for the
rest. Add a lit test from the reproducer.

*Size: ~1–2 hours.*

### B2. The Yices adapter doesn't compile against Yices 2.7.0 *(fixed upstream in `5373d078`, 2026-11-24)*
**Status (2026-12-01):** fixed upstream ("build the Yices backend with
Yices >= 2.7"), merged into our branch. Not tried here (no Yices built).

**Problem:** Yices renamed a status enum. CI pins 2.6.1, but Homebrew ships
2.7.0, and `Yices2SolverImpl.cc:182-186` fails against it.

**Fix:** accept both spellings, guarded on `__YICES_VERSION_MAJOR`.

*Size: ~1 hour.*

### B3. `units_z3`'s `expr.neg` fails with Z3 5.1.0
**Problem:** the test compares the simplifier's output syntactically, which
changes between Z3 versions.

**Fix:** check that the result is equivalent (have Z3 prove it), not
identical.

*Size: small.*

### B4. A mistyped `--horn-...` option prints the help and exits 0 *(found 2026-12-01)*
**Problem:**
- `seahorn --horn-no-such-thing file.ll` and
  `seahorn --horn-bmc-solver-timout=5 file.ll` print the whole `--help` and
  exit 0, in both build trees. `seahorn --zzz-unknown file.ll` says
  "Unknown command line argument" and exits 1.
- So a typo in any option starting with `h` (every `--horn-*` option) runs
  nothing, and a script or lit test that only checks the exit status
  passes. A lit RUN line with such a typo gives no answer.
- **Cause (likely):** LLVM's `-h`, its alias for `--help`, takes any unknown
  argument that starts with `--h`. Not checked in LLVM's source.
- It is also why `--horn-bw-opt` in a build without Bitwuzla prints the help
  and exits 0, instead of "Unknown command line argument" and exit 1.

**Fix:** in `tools/seahorn/seahorn.cpp`, drop or rename the `h` alias before
the command line is parsed (e.g. through `llvm::cl::getRegisteredOptions()`),
then check that a typo gives exit 1 and `-h`/`--help` still work. Look for
the same in `sea`'s other tools.

*Size: small, plus a lit test.*

### B5. `BvOpSem2` does not handle `llvm.abs`, so mono BMC can report false bugs *(found 2026-12-02; filed: seahorn/seahorn#625, 2026-12-16)*
**Investigated 2026-12-16:** confirmed on upstream `dev18` (4c54ad28): the default case at
`BvOpSem2.cc:1952-1955` (upstream lines) havocs the result. Also unhandled: `llvm.sadd.sat`,
`llvm.ssub.sat`, `llvm.bitreverse` (from a plain loop too), `llvm.expect.with.probability`.
Handled: `fshr`, `ctpop`/`ctlz`/`cttz`, `bswap`. `vector_reduce_add` never appears (no loop
vectorizer in `seaopt`). Affects `gcd_1`, `gcd_2` and `gcd_3`, every target, and the `vcc` profile.
False alarms only. The CHC encoding (#604) and the sea-mlir export (#616) already handle `abs`.
The record below is kept as it was.
**Problem:** LLVM 18's optimizer turns `if (a < 0) a = -a;` into
`@llvm.abs.iN`. `BvOpSem2`'s intrinsic switch has no case for it; its default
makes the result nondeterministic (`lib/seahorn/BvOpSem2.cc:1970-1973`, with
"Warning: unhandled instruction"). SV-COMP's `bitvector/gcd_1` (safe) is
then `sat` with every solver, with the counterexample x = 32, y = 16, where
the C program is correct. With the two calls replaced by `sub`/`icmp`/`select`
in the bitcode, it is `unsat`. Safe programs can be reported unsafe; unsafe
ones are still found.

**Fix:** a case for `Intrinsic::abs` (`ite(x <s 0, -x, x)`; the `i1` flag
says whether `abs(INT_MIN)` is poison), and a lit test from `gcd_1`. Check
the other intrinsics LLVM 18 emits: `BvOpSem2.cc` names `smax`, `smin`,
`umax`, `umin` and `fshl`, but not `abs`, `bitreverse`, `sadd_sat`,
`ssub_sat` or `vector_reduce_add` (grep), so those take the default.

*Size: small, plus a lit test.*

### B6. On Apple targets, an asm barrier SeaHorn models elsewhere becomes nondeterministic *(found 2026-12-02; corrected the same day; filed: seahorn/seahorn#627, 2026-12-16)*
**Investigated 2026-12-16:** not Apple-specific. Every non-x86 target (AArch64, ARM and RISC-V
Linux too) gets plain `"=r,0"`; only x86 adds clobbers. Upstream line 844. False alarms only.
Also, on every target, an asm whose result is not a multiple of 16 bits (`char`, `_Bool`) is
rejected (`BvOpSem2.cc:828`). Natively on this Mac, `aws_nospec_mask_harness` and
`sliced_aws_byte_cursor_read_u8_harness` are `sat` (checked again); x86_64 bitcode gives `unsat`.
Filed as a smaller problem: it affects only non-x86 targets, but the README advertises macOS.
**Problem:** AWS C Common's `aws_nospec_mask` has `__asm__ __volatile__("" :
"+r"(index))`, a compiler barrier that returns its input. `BvOpSem2` copies
the input to the output when the asm's constraint string starts with
`"=r,0,"` (`lib/seahorn/BvOpSem2.cc:862`). Clang gives
`"=r,0,~{dirflag},~{fpsr},~{flags}"` on x86 Linux, which matches, but plain
`"=r,0"` for arm64 and armv4t macOS, which does not: SeaHorn logs "Cannot
handle inline assembly", and the value, and everything computed from it, is
nondeterministic ("unhandled instruction"). `sea`'s `-m64` compiles for the
host, so on Apple Silicon this happens by default; on SV-COMP's
`sliced_aws_byte_cursor_read_harness` (safe) the assertion `cur.ptr ==
old_cur.ptr + length` is then `sat`. *(First written as "SeaHorn leaves
inline asm uninterpreted"; the plan 4.1 review showed it is the target.)*

**Fix:** accept the constraint `"=r,0"` exactly as well as the prefix
`"=r,0,"` (and check the other cases of that switch the same way), with a
lit test compiled for arm64.

*Size: small.*

### B7. A `memcpy` with a symbolic length is not exact in the default memory model *(found 2026-12-02; filed with B13: seahorn/seahorn#628, 2026-12-16)*
**Investigated 2026-12-16:** one of four separate faults in `BvOpSem2`'s symbolic-length
`memcpy`/`memmove` (upstream `dev18` lines):
1. The length is assumed a multiple of the word size (`makeMemAligned`,
   `BvOpSem2RawMemMgr.cc:727`, `:878-907`, from #540). Executions with any other length are
   dropped, which **hides bugs**. It applies to both representations, and to symbolic `memset`
   unless `--horn-bv2-allow-partial-word-memset`.
2. The copy is dropped when the destination is not 4-aligned (`BvOpSem2MemRepr.cc:386-411`,
   `:579-603`). This is B13.
3. The source alignment is ignored (`BvOpSem2.cc:2000, 2006`), giving false alarms.
4. The array representation copies at most `--horn-array-sym-memcpy-unroll-count` bytes
   (default 16), silently. This is B7, not the no-op path named below.

Lambdas avoid only fault 4. Word size 1 avoids 1 to 3. verify-c-common works around these by
hand, with `horn-bv2-word-size: 1` on 42 of its 172 jobs. Also corrected:
- "Logs only in debug builds" is wrong: `DOG` is `LOG("opsem")`.
- On x86_64 bitcode, length <= 128 with unroll 256 is `unsat`.
- The arm64 results were also affected by B6.
**Problem:** in the same AWS harness, `memcpy(dest, slice.ptr, len)` with
`len` symbolic and the source aligned to 1, then `dest[i] == src[i]` for
some `i < len`: the default memory model (memory as arrays) answers `sat`,
even for lengths up to 128 and with `--horn-array-sym-memcpy-unroll-count=512`.
With `--horn-bv2-lambdas` (where `memcpy` is a lambda) it is `unsat`. Not
looked into further: probably the "unsupported memcpy due to size and/or
alignment" path (`BvOpSem2MemRepr.cc:601-603`), which keeps the destination
as it was, and logs that only in debug builds.

**Fix:** find which path the copy takes; make it exact, or make it say so in
release builds (a warning, as for unhandled instructions), so that a `sat`
based on it can be told apart.

*Size: medium.*

### B8. The BMC formula changes from run to run, even from the same bitcode *(found 2026-12-02)*
**Updated December 20.** Four dumps of one bitcode file produced four
orders of the same 44 declarations. Removing the declarations left two
variants. No conflicting solver answers were observed. Two sources:
- The main one is already reported upstream as seahorn/sea-dsa#198 (open, 2026-11-22): with
  `--sea-dsa=ci` (what `sea bpf` uses), node ids follow pointer hashes, so `ShadowMem`'s order of
  shadow regions, and with it the formula, changes from run to run.
- The order of declarations in `-o` files comes from `toSmtLibDecls` iterating an
  `unordered_set` of `Z3_func_decl` pointers (`Z3.hh` lines 290-298 on `dev18`). It changes
  only the printed file, so it can't explain the timing spread in the in-process solve.
  [SeaHorn #633](https://github.com/seahorn/seahorn/issues/633) covers this printing step.

**Problem:** `seahorn -o FILE` on one `task.bc` (random program p0046) four
times gives four different SMT-LIB files: the same declarations, in other
orders. Z3's time follows: `sat` in about 1.25 s in four runs, no answer in
60 s in four others. With ASLR off (code and stack fixed), macOS's allocator
still randomizes the heap and the files still differ, so some order in the
formula's construction follows heap addresses (perhaps containers keyed or
sorted by pointer). It makes one-run timings unrepeatable and is probably
the "front end names constants differently from run to run" item parked
earlier. Seen again in plan 4.1's repeat (2026-12-03): p0046 `sat` with
both Z3 engines in 1.56 s, then time-outs at 120 s (one reason 4.1's B8
failed, G6).

**Fix:** find the container whose order follows addresses (in `BvOpSem2`,
the VC generation, or `ExprFactory`'s ordering) and order it by a stable id;
then check that `-o` gives the same file every time.

*Size: medium (finding it); the fix is likely small.*

### B9. A dead `br i1 undef` makes the BMC formula lose most of the program *(found 2026-12-03; filed: seahorn/seahorn#629, 2026-12-16)*
**Investigated 2026-12-16:** cause **confirmed** in lldb. `resetSide()` in `intraBr` (upstream
line 3717; ours 3778) clears the shared side vector: from 767 constraints to 1 on `condg`, and
from 5457 to 1 on `indp3`.
- **Scope:** only `undef`/`poison` conditions, including a `switch` on them (LowerSwitch makes
  it a `br`). `br i1 true/false` and constant expressions are folded before VC generation.
- **Undef as 0 is not the cause** of the clearing, but should still change.
- **Fix:** drop `resetSide()` (lines 3717, 3728); the next line already guards the edge.
  Size: small.
- **Who is affected:** `--bmc=opsem`, with any solver. Not affected: Spacer, `--bmc=mono`,
  `--bmc=path`, and `--horn-vcgen-only-dataflow=true`. verify-c-common's default config sets
  the last one; its cex/pcond/vac configs don't.
- **Workaround:** `--horn-nondet-undef=true`.
- **Reproducer:** a well-defined C reproducer (with a NULL check) is in the issue. Whether the
  branch appears depends on the bound.
- **Also seen:** `--horn-vcgen-only-dataflow=true` without `--horn-gsa` segfaults on these
  inputs (not investigated).
**Problem:** in SV-COMP's `array-fpi/condg` and `indp3` (both safe), the
front end's optimizer leaves `br i1 undef, label %ok, label %verifier.error`
in a block reached only when `N <= 0`, which the program already excludes.
Mono BMC answers `sat` with every solver, even with `N == 1` forced. The
formula (`seahorn -o`) then has none of the entry block's assumptions and
none of the 201 loop blocks; with the `undef` replaced by `true` in the
bitcode they are all there, and the answer is `unsat`. Likely cause, not
confirmed: `Bv2OpSem::intraBr` evaluates the constant `undef` as 0
(`BvOpSem2ConstEval.cc:17-29`), and on the edge the branch does not take it
calls `C.resetSide()` (`BvOpSem2.cc:3778`), which clears every side condition
gathered so far, not just this edge's (`OperationalSemantics.hh:156`;
`VCGen.cc:369` runs `execBr` per edge in one shared context).

**Fix:** confirm in a debugger; then guard only the edge (the
`errorFlag`-or-false constraint under the edge's path condition) instead of
clearing the side, and treat `undef` as nondeterministic, not 0. A lit test
from `condg`.

*Size: small to medium. Serious: it can turn any safe program with such a
branch into a false alarm, with every solver.*

### B10. Reads of memory the program never wrote can take different values *(found 2026-12-03; investigated 2026-12-16: by design, not filed)*
**Investigated 2026-12-16:** not filed. Upstream treats reading uninitialized memory as undefined
behavior on purpose, and closed three earlier reports of it as such: #152 (2018), #541 and #501
(2023). verify-c-common always fills memory with `nd_*()` or `memhavoc` first. Corrections:
- SeaHorn's `PromoteMalloc` (malloc in `main` becomes an alloca) is part of the cause.
- MemCpyOpt deletes the `memcpy` only in `aws_string_new_from_array` and `aws_byte_buf_write`;
  the other two copy with a byte loop, which GVN/SROA fold.
- It can also **miss** bugs, not only cause false alarms: after -O3 an `assume(undef)`
  evaluates `undef` as 0 (as in B9).
- `freeze` would not fix it; the contents must be fixed at allocation.
- `CanReadUndef` warned on 3 of the 7 tasks.
- SV-COMP's `sep` siblings without the init loop are labelled `def-behavior: false`, so `sep`'s
  `true` looks like a labelling inconsistency.
A feature request (an opt-in "uninitialized = stable nondet" mode) would be legitimate; a bug
report would not.
**Problem:** C gives an uninitialized object one (unknown) value. LLVM treats
it as `undef`, which each use may see differently, and SeaHorn follows LLVM:
`seapp --promote-nondet-undef` gives each `undef` its own nondet call, and
`-O3` folds some reads of an uninitialized array and not others, and deletes
a `memcpy` whose source was never written. On 7 safe SV-COMP tasks this
gives `sat` with every solver: `reducercommutativity/sep` (`int x[N]` read
before written), `aws_ptr_eq_harness` (`void *p1, *p2;` read 4 times as 4
values), `aws_byte_buf_reset_harness` (`_Bool zero_contents;`), and 4 AWS
tasks copying `malloc`'d buffers never written (`aws_byte_buf_write`,
`write_from_whole_buffer`, `init_copy`, `aws_string_new_from_array`; the
first also needs B7 and B11). Each was `unsat` once the values were set to
nondet values first (journal 2026-12-02, step 4.1, "B4: the 15 sat
answers").

**Fix:** before the optimizer, give each `alloca` and `malloc` result
nondeterministic contents that every read agrees on (or `freeze` each
`undef`). A `sea` option at least, with a warning when the front end finds
uninitialized reads (`CanReadUndef` already counts some).

*Size: medium.*

### B11. `sea`'s default front end assumes `__builtin_*_overflow` never overflows *(found 2026-12-03; filed: seahorn/seahorn#626, 2026-12-16)*
**Investigated 2026-12-16:** worse than recorded. It also **misses bugs**: seapp's InstCombine
turns the hand-written check `a != 0 && a * b / a != b` into `llvm.umul.with.overflow` before
the lowering, so that check becomes `false` too. A reachable overflow error is reported as
safe by plain `sea bpf` (`unsat`) and `sea bpf --bmc=opsem` ("no assertion was found").
The default dates from c6923fc1 (for CHC and Clam, which use unbounded integers). `seahorn`
already keeps the intrinsics in BMC mode (#341). verify-c-common and the `vcc` profiles set
`with-arith-overflow: true`, but nothing documents the default.
**Problem:** without `--with-arith-overflow`, `sea` passes
`--horn-keep-arith-overflow=false`, and `LowerArithWithOverflowIntrinsics`
replaces the overflow flag with `false`
(`lib/Transforms/Scalar/LowerArithInstrinsics.cc:59`). AWS's
`aws_add_u64_saturating` then never saturates: 6 safe AWS tasks are `sat`
with every solver, and `unsat` with `--with-arith-overflow`.

**Fix:** keep the intrinsics by default (`BvOpSem2` handles them: the 6
tasks answer `unsat` with them kept), or print a warning when a flag is
replaced.

*Size: small.*

### B12. Freeing a deep expression overflows the stack, and the answer is lost *(found 2026-12-03; filed: seahorn/seahorn#630, 2026-12-16)*
**Investigated 2026-12-16:** cause **confirmed**, and it is not Bitwuzla's. The deep chain is a
large global array's initializer: `MemFill` builds one nested `store` per word. A 3.2 MB
zero-initialized global (`long long a[400000]`) reproduces it with plain `sea bpf --bmc=opsem`
and the default Z3. Checked again myself:
- Stdout to a file or a pipe: exit 252 and no answer. On a terminal: `sat`, then exit 252.
  The same with `-m64`, with `N = 100000`, and with x86_64 and i386 Linux bitcode.
- `-o FILE` crashes before solving (no answer even on a terminal; an empty file). A second
  recursion, `ZContext::allDecls`, would also need fixing.
- `--bmc=mono` and Spacer answer `sat` normally. `--horn-bv2-max-gv-init-size` avoids it, but the
  skipped globals become unconstrained.
- The crash handler's full stack on `break-1`: 116,066 frames, 58,028 of them `freeNode`, from
  `SymStore::~SymStore` in `BmcEngine::~BmcEngine` (the Z3 engine, not only `SolverBmcEngine`).
- In the 4.1 run, 14 tasks crashed this way with `z3` (8 `array-industry-pattern`, 6
  `array-lopstr16`, global arrays of 10^5 to 10^6 elements) and 16 with `smt-bw`. Three rerun on a
  terminal each print `unsat`, then crash. (`array_range_init` is expected `false`, so that
  `unsat` is just the bound of 50.)
Correction to the text below: the signal is SIGILL because macOS can't deliver the SIGSEGV with
no alternate signal stack. The investigator's "tested with a local patch" claim for an iterative
`freeNode` left no saved output, so the issue calls the fix untested.

**Problem:** `ExprFactory::freeNode`, `Deref` and `Remove` recurse once per
node, so freeing a long chain (58,000 frames deep here) overflows the 8 MB
stack: `SolverBmcEngine`'s destructor, from `SymStore`'s destructor, at the
end of `BmcPass::runOnFunction`. The answer was printed to `outs()` before,
but it is buffered when stdout is a file, so it is lost: the run exits by a
signal (shown as SIGILL, 132) with no answer. Seen on `array-lopstr16/
single_elem_safe` and `partial_lesser_bound-1` with Bitwuzla (`unsat` under
a pseudo-terminal, where `outs()` is unbuffered). 14 other tasks end with
the same signal with every solver; the few crash reports macOS wrote for
them show the same recursion.

**Fix:** free nodes with a work list instead of recursion; flush `outs()`
after printing the answer.

*Size: small to medium.*

### B13. With `--horn-bv2-lambdas`, a copy the loop version proves is still `sat` *(found 2026-12-03; filed with B7: seahorn/seahorn#628, 2026-12-16)*
**Investigated 2026-12-16:** a modeling error, not a real counterexample. `aws_byte_buf_write`
does `memcpy(buf->buffer + buf->len, ...)`, which has `align 1`, so the lambda representation
treats it as a no-op: B7's fault 2. Our own log already said "Interpreting memcpy as noop".
It is `unsat` with `--horn-bv2-word-size=1`.
**Problem:** `aws_byte_buf_write_harness` with its buffers filled, overflow
kept and `len <= 10` is `unsat` with Bitwuzla when the `memcpy` is written as
a byte loop, but `sat` with `--horn-bv2-lambdas` and the `memcpy` kept (585
formula checks SAME, the model checked; Z3 times out at 300 s). So either
the lambda model's `memcpy` is also inexact here, or something else differs.

**Fix:** find the failing assertion (one at a time) and compare the two
memory models on it.

*Size: medium.*

---

## C. CI

### C1. CI's Z3 4.8.9 gets signed multiplication overflow wrong *(parked)*
**Problem:** in 135 cases at widths 1–4, Z3 4.8.9's `bvsmul_no_overflow`
disagrees with exact arithmetic. SeaHorn's CI image uses that Z3, so
`smt-z3` there may answer wrongly on overflow checks.

**Fix:** check widths 8–64. If they're affected too, write a C reproducer
and upgrade the image's Z3.

*Size: ~1 hour.*

### C2. Buildpack workflow: mixed-case owner and a misleading notice *(parked)*
**Problem:**
- `buildpack-deps.yml` still uses the mixed-case owner, so a fork with
  capitals can't publish its own image.
- The fallback notice says "not found" for any `docker manifest inspect`
  error.

**Fix:** lowercase the owner, and print the real error.

*Size: small.*

---

## D. Local experiments

The notes tracker contains summaries. The local examples and raw logs stay local.

### D1. The examples lose operations to the optimizer *(parked)*
**Problem:** in `scratch/mwe/`, the optimized bitcode leaves out
operations:
- `divshift*.c` has no `urem`, `srem` or `shl`;
- `inc*.c` has no addition.

Also:
- `branch.c` has no `unsat` twin;
- memory is tested with 4-byte accesses only.

**Fix:** new examples, checked with `--keep-temps` and `llvm-dis`.

*Size: ~1–2 hours.*

### D2. The benchmark's memory guard depends on how much macOS compresses *(found 2026-12-03)*
**Problem:** `scratch/bench_run.py` kills a run whose resident memory
(`ps` rss) passes 12 GB. macOS keeps compressed pages out of the resident
count, so the same run measures differently with different memory
pressure. Z3 on `aws_priority_queue_s_sift_up_harness`: 10.4 GB in the
timed run (solved), 12.9 to 13.4 GB in the repeat (killed), 12.97 to 13.20
GB in three hand reruns, with a footprint (compressed pages included) of
17.5 to 18.9 GB.

**Fix:** guard on the footprint (`proc_pid_rusage`'s
`ri_phys_footprint`), or set the guard well away from any task's peak;
record the footprint as well as the resident peak.

*Size: small.*

---

## E. Bugs in Z3 (we can only report them)

### E1. Z3: wrong `sat` on an equality between lambdas *(filed: MidVC/seahorn-bitwuzla-notes#1, 2026-11-26)*
Z3 answers `sat` on a 15-line unsatisfiable formula with an `ite` over
lambdas. Its model breaks the assertion by its own `get-value`, and
`model_validate` stays silent.
- **Still wrong** in 5.4.1 and in the 5.4.2 nightly. `sat.smt=true`
  answers right.
- **The array-model half is fixed** in 5.4.1. Bitwuzla 0.9.1 still gets it
  wrong.

**Next:** report the lambda formula to Z3 (the checklist is in the issue).

### E2. Z3 5.1.0: wrong model after a check that ran out of time *(parked, found 2026-12-01)*

**Test workaround, updated December 20.** Commit `0e1c21af` prints the solver
name and skips only Z3 5.1.0's model assertion on the immediate retry
after an unscoped 1 ms timeout. It still checks the retry answer, the
post-pop models and the Bitwuzla retry model. The targeted case passed
three times locally. The Bitwuzla CI job passed all 75 tests at `5665f07c`.
The Z3 investigation remains open in the notes tracker. The earlier
proposals below are historical.

**Problem:**
- A check cancelled by Z3's `:timeout` can leave the next `sat` check with
  a wrong model: `sat` is right, but the values break the assertions.
- It happens only on Z3's non-incremental path (no `push`, no
  assumptions), and mostly under load.
- **Reproduced with Z3 alone** (no SeaHorn), 100 runs per case, with 20
  busy loops on 10 cores:
  - 8 to 16 bad models;
  - 0 with a `push` first;
  - 0 wrong answers on an unsat formula;
  - 0 when idle, except 2 in the first cold runs.
- **Who meets it:**
  - Mono BMC never does: it does one check.
  - Path BMC might (upstream code).
  - Our unit test `bitwuzla.set_timeout on ground checks`
    (`units/units_bitwuzla.cpp:3997`, branch `bitwuzla-support`) fails in
    its Z3 pass 4 times in 30 under heavy load, at its model check after a
    run-out. It never failed at lighter load, and it passed in every full
    run. CI could hit it on a busy runner.
  - **CI hit it (2026-12-02 UTC, #618 on `8e83574b`):** the `bitwuzla` job
    failed with 62 of 63 test cases passing, at
    `units_bitwuzla.cpp:4153`, `CHECK(factored)`, `z2 = 0`, after the 1 ms
    run-out and a `reset()` (no push), which is this bug's pattern. The
    log names the solver only by a pointer; the Z3 pass is the one that
    failed this way before. Not rerun
    (https://github.com/seahorn/seahorn/actions/runs/46781324495).
  - **CI hit it again (2026-12-07 UTC, #618 on `95567415`):** the same
    check, now `units_bitwuzla.cpp:4159`, `z2 = 0`, `ms = 1006`; 63 of 64
    test cases passed (6897 of 6898 checks). The failure is inside the
    step "Build SeaHorn with Bitwuzla", so the next step (opsem and opsem2
    with Bitwuzla) was skipped and did not run at all. The other jobs
    (test, clang-format, licensing, lint) passed. Not rerun
    (https://github.com/seahorn/seahorn/actions/runs/47895126847).
  - **Why the log does not say which solver:** the test's label
    `INFO((s == &bzla ? "Bitwuzla" : "Z3"))` prints as a pointer
    (`logged: 0x55759a7457ba`), not as the name.

**Fix:**
- **Our test (small, ~30 min):** after a check that ran out of time, check
  only Z3's answer, not its model; keep the model check for Bitwuzla; add
  a comment pointing to this bug. Or check Z3's model only after a `push`.
  Also make the label print the solver's name (for example,
  `INFO(std::string(s == &bzla ? "Bitwuzla" : "Z3"))`).
- **Report to Z3 (~1 h):** first try Z3's current release and look for an
  existing issue. The reproducer (`repro2.cpp`, `matrix.sh`,
  `summary.txt`) is local, in
  `~/builds/seahorn/results/z3-cancel-model-2026-12-01/`.

---

## F. Bugs in Bitwuzla (we can only report them)

Found while adding `--horn-bw-opt` (2026-12-01), in Bitwuzla 0.9.1. Our
adapter works around each. Before reporting any, try Bitwuzla's current
release and look for an existing issue. Probes are local, in
`~/builds/seahorn/results/step-3.1-2026-12-01/probes/` and `review-probes/`.

### F1. The string option setter doesn't check numeric ranges
**Problem:** `Options::set("rewrite-level", "7")` is accepted (the maximum
is 2), and so are `nthreads=0` (minimum 1) and `abstraction-bv-size=1`
(minimum 3); `seed=-1` becomes 2^64-1 (maximum 2^32-1). The typed
`set(Option, uint64_t)` refuses all of them. The string setter checks the
name, Boolean spellings, that a number is digits, and mode names, but not
the range (`src/api/cpp/bitwuzla.cpp:527-551`).

**Next:** check whether the `bitwuzla` binary accepts `--rewrite-level=7`
too; report with the probe.

*Size: ~1 hour.*

### F2. `memory-limit` overflows above 2^44 MB
**Problem:** the limit in MB is multiplied by 2^20 with no check
(`src/resource_terminator.cpp:34`): 2^44 becomes no limit, 2^44+1 becomes
1 MiB. (Our adapter accepts at most 2^44-1.)

**Next:** report with a one-line reproducer.

*Size: ~30 min.*

### F3. `check-model` and `check-unsat-core` ignore the time and memory limits
**Problem:** both solve again in a fresh context, without the user's
terminator (`src/check/`). A fresh review's probe ran 155 ms past a 674 ms
deadline (the answer was right). With either option on, a time limit is
not a bound.

**Next:** ask whether this is meant; if not, report.

*Size: ~1 hour.*

### F4. After a check under assumptions throws, the assumptions stay asserted
**Problem:** `check_sat(assumptions)` pushes a scope, asserts the
assumptions, and marks the scope for popping only after `solve()` returns
(`src/api/cpp/bitwuzla.cpp:1608-1633`). An exception (e.g. "model check
failed") skips that, so later checks still have the assumptions: an early
review showed a wrong `unsat` that way. Bitwuzla's header says an instance
may be unusable after an exception, so this may be meant. (Our adapter now
answers `unknown` after any check that throws, until `reset()`.)

**Next:** ask upstream whether an instance is usable after an exception;
if it should be, report.

*Size: ~1 hour.*

### F5. Local search's `move()` may loop without asking the limits *(theoretical, found 2026-12-01)*
**Problem:** `LocalSearch::move()` repeats `select_move` without asking
the terminator or the step budget, and a conflict at a root costs no
propagation (`src/lib/ls/ls.cpp:700-730`). So in principle a check could
run past both the step limits and the time limit. A fresh review could
not build a case: the condition that allows it also makes bit-level
simplification fold the root to false.

**Next:** try to build a case; if none, ask upstream whether the loop is
bounded.

*Size: ~half a day.*

---

## G. Waiting on the user (actions and decisions, not issues)

Added 2026-12-02. Each needs the user's go-ahead; none blocks the next
plan step.

### G1. Push `95567415` (local search's budget) to #618
The commit is local. After the push, update the PR description (engine
options: local search alone gets a budget). #618's CI will still fail on
E2 until that is dealt with.
**Done 2026-12-07** (the user asked): pushed (`8e83574b..95567415`), and
#618's description updated (the budget, the test counts, the warning).

### G2. Commit and push the notes
Uncommitted in `research-notes/`: the 3.2 journal (with its correctness
case), the 3.1 journal's CI note, the `sessions.md` entries for 3.2 and
4.1, and the 4.1 journal (with its correctness case; done 2026-12-07).
**Done 2026-12-07** (the user asked): committed and pushed as `f6b4a7b`,
with a new `results/` folder holding the benchmark campaign's tables.

### G3. A leftover `seahorn` process
PID 23438, started 2026-12-01 by a review probe (the vacuity solver with
unlimited local search, A6), uses one core at about 99% and never ends.
The agent could not kill it. **Action:** `kill 23438`. Until then, it
takes a core from every timing measurement (plan 4.1).
**Update 2026-12-06:** gone; the reboot on 2026-12-04 ended it. Nothing
left to do. (It ran through all of 4.1's timed runs.)

### G4. Decide on a parallel portfolio for local search
Not built in 3.2: Bitwuzla's `preprop` already runs local search with a
budget and then bit-blasts, and nothing yet shows local search beating
bit-blasting on SeaHorn's formulas. The recommendation is to decide after
4.2 measures local search's time to the first counterexample.

### G5. 3.2's L5 was not met as written
L5 asked for 5.0 to 6.0 s of solving with unlimited local search and a 5 s
limit. The run gave 4.99 s (CPU time, a little under the wall-clock
deadline). After the run the check was changed to 4.8 s, the timeout
row's bound since plan 2.2; recorded in the journal and the plan.
**Decide:** accept the change, or ask for a different check.

### G6. 4.1's B8 (repeatability) and part of B13 were not met as written
B8 asked that a task solved in one run and not in the other took at least
75% of the 120 s limit in the run that solved it. The repeat (50 tasks)
had 4 such runs, far below: p0046 with both Z3 engines (1.56 s, then
time-outs: B8 above), and `aws_priority_queue_s_sift_up_harness` with both
Z3 engines (34 to 38 s, then killed by the memory guard: D2). The other
half, a median time difference of at most 10%, was met (1.4%). No answer
changed. Recorded as failed in the journal and the plan; not redefined.
B13 (2026-12-07): the final `verify_all` passed every row, but B13 also
said the other rows' numbers stay as in 3.2's final run. Four rows differ
(`units`, `vacuity`, `random`, `localsearch`), each in a count that
depends on a time limit: Z3's time-outs, the 1 to 50 ms script checks,
a measured time. No `smt-bw` answer differs (the 4.1 journal lists each
one).
**Decide:** accept both as measured, or ask for a fix first (B8's
ordering, D2's guard) and a new repeat.
