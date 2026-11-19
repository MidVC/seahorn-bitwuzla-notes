# Parked

## Build Bitwuzla 0.9.1 locally and make CMake find it
**Status:** parked 2026-10-02
**Progress 2026-10-14:** Build and standalone link completed (plan 0.1);
see `journal/2026-10/2026-10-14-bitwuzla-build-and-link.md`.
Only SeaHorn CMake integration remains (plan 1.1). Context below records
the original parked state.
**Context:** This is the first prerequisite for any adapter code. The
   course notes covered only the 0.9.1 API and build sources. No library
   has been built or linked yet. SeaHorn finds optional solvers with a
   `find_package(...)` call that sets `-DWITH_<X>` (Yices pattern at
   CMakeLists.txt:164-168).
**Why parked:** Bootstrap session; notes setup was the priority.
**To resume:** Try `brew info bitwuzla` first, otherwise build from source
   (Meson + Ninja; needs GMP, CaDiCaL, SymFPU). Write a 10-line C++
   program that checks `x + 1 = 0` on 8-bit `x` and prints `x`. Then
   draft `cmake/FindBitwuzla.cmake`.
**Effort estimate:** ~half-day
**References:** durable/adding-a-solver-backend-touches-these-files.md

## Decide whether to install Yices2 as a second reference adapter
**Status:** parked 2026-10-02
**Context:** Yices2 is NOTFOUND in the current build, so only `smt-z3` can be
   run as a generic adapter. The Yices adapter is the closest structural
   model for Bitwuzla (marshal file, assumption map). Running it would let
   us compare three solvers.
**Why parked:** Not needed until a differential harness exists.
**Progress 2026-10-14 (plan 0.3):** Homebrew core now has `yices2` 2.7.0,
   but SeaHorn's adapter does not compile against it (status enum renamed;
   see durable/adding-a-solver-backend-touches-these-files.md). Installing it
   globally also turns `WITH_YICES2` on in the main build at the next
   reconfigure, so it was uninstalled again. Decision: no Yices in either
   build until plan 1.8.
**To resume:** Pick one. (a) Build Yices 2.6.x (CI uses 2.6.1) into
   `~/opt/yices-2.6.x`, then pass `-DYICES2_HOME=` explicitly; this needs no
   SeaHorn change. (b) A small upstream fix that accepts both enum spellings
   (guard on `__YICES_VERSION_MAJOR`); this needs the professor's OK, like the CI fix.
   Then `YICES2=... bash scratch/build_seahorn_clam.sh` and
   `bash scratch/run_bmc_baseline_0.3.sh y2`.
**Effort estimate:** ~1 hour for (a)
**References:** journal/2026-10/2026-10-02-bootstrap-and-z3-baseline.md

## Verify course notes §5–§8 against source
**Status:** parked 2026-10-02
**Context:** The BV operation map, memory representation, Expr internals,
   and Bitwuzla API claims are still secondary-source. The encoder depends
   on them being right (division-by-zero semantics, extract/extend indices,
   wide numerals).
**Why parked:** The integration-path sections came first.
**To resume:** For each operation in §5.2, find its case in
   `MarshalYices.cc` and the Bitwuzla `Kind`. Record the result in
   `durable/bv-op-map-seahorn-to-bitwuzla.md`.
**Effort estimate:** ~2 hours
**References:** URA/SEAHORN_BITWUZLA_COURSE_NOTES.md §5–§8

## Upstream fix: lit opsem_opts never reaches CI widemem runs or opsem2
**Status:** parked 2026-10-14. **Resumed and fixed 2026-10-21** on branch
   `fix-ci-opsem-opts` (fork `MidVC/seahorn`), because the professor asked
   for the fix in a separate branch. The PR to `seahorn/seahorn` `dev18` is
   being opened by the user. See `journal/2026-10/2026-10-21-ci-opsem-opts-fix.md`.
**Context:** CI passes `-D opsem-opts=` but `lit.cfg` reads `opsem_opts`,
   so the widemem/extra-widemem CI jobs test the default memory model.
   Separately, `opsem2/lit.cfg` appends the params only to `%seabmc`, which
   no opsem2 test uses. Both were confirmed by counting the flag in executed commands.
**Why parked:** Not on the Bitwuzla critical path. The local script works around it.
**To resume:** Change `seahorn-docker.yml:72,74` to `opsem_opts` (or make
   lit.cfg accept both spellings), and append `opsem_extra_params` to `sea`
   and `sea_fpf` in `opsem2/lit.cfg`. (Already checked locally: with the
   flag applied, widemem and extra-widemem pass 125 + 1 XFAIL, so the fix
   uncovers no failures.)
**Effort estimate:** ~1 hour
**References:** journal/2026-10/2026-10-14-lit-baselines.md

## Test AUTO detection against a real system-wide Bitwuzla (Homebrew)
**Status:** parked 2026-10-22
**Context:** Since 2026-10-22, `WITH_BITWUZLA=AUTO` searches the system
prefixes, which include `/opt/homebrew` on this Mac. The test script used
`CMAKE_PREFIX_PATH` as a stand-in for them. It is unknown whether
Homebrew's `bitwuzla` 0.9.1 bottle ships a shared library, and whether it
passes the link test with SeaHorn's Homebrew-LLVM-18 flags
(`-nostdinc++ -I.../llvm@18/include/c++/v1`).
**Why parked:** it needs `brew install bitwuzla`, which changes the
machine, and it would also turn Bitwuzla on in `build-clam/`. That is the
user's call.
**To resume:**
1. `brew install bitwuzla`.
2. Configure a throwaway tree with the test script's base flags and no
   Bitwuzla settings. Expect "Found Bitwuzla library:
   /opt/homebrew/lib/libbitwuzla.dylib" or an "Ignoring" warning.
3. Check that `build/` still uses `BITWUZLA_HOME`.
4. `brew uninstall bitwuzla`, or set `WITH_BITWUZLA=OFF` in `build-clam/`.

The test script skips its "nothing installed" cases while a system
Bitwuzla exists.
**Effort estimate:** ~30 min
**References:** journal/2026-10/2026-10-22-bitwuzla-smart-detection.md


## Does smt-z3 drop factors of an n-ary bvmul after simplification?
**Status:** parked 2026-11-08
**Context:** Z3's encoder keeps only the first two arguments of `bvmul`,
`bvxor`, `bvsub`, the divisions and more (`ExprToZ.def:217-259`). Opsem
sends non-memory terms through Z3's simplifier and back by default
(`--horn-bv2-simplify-nonmem`, `BvOpSem2.cc:144,2917`), and Z3 flattens
`bvmul`. If a 3-argument `bvmul` reaches the solver, `smt-z3` would drop a
factor and could answer wrongly. Bitwuzla encodes it correctly, so the
two solvers would disagree with Bitwuzla right.
**Why parked:** an upstream question, found during the 2026-11-08
verification; not needed for the Bitwuzla work.
**Update 2026-11-10:** the formula check settles half of it. The unit test
`bitwuzla.encoding check` shows that Z3's encoding of a 3-argument `bvmul`
differs from Bitwuzla's, which keeps every factor. On opsem/opsem2, every
formula Bitwuzla could encode was proved equal to Z3's encoding (0
`DIFFERENT`). So no such `bvmul` reached the solver there, except perhaps
inside the memory formulas that Bitwuzla cannot encode yet (plan 1.6).
Rerun the formula check after 1.6: a `DIFFERENT` on an n-ary `bvmul` would
be this bug.
**Update 2026-11-10 (after 1.6):** with memory encoded, opsem/opsem2 gave
2953 formulas `SAME`, 0 `DIFFERENT`, so none reached the solver with the
test suites' flags. The whole review (journal 2026-11-10, whole review)
adds: `xor` (Bool) has the same two-argument limit (`ExprToZ.def:41`), and
a reviewer probe has opsem's simplifier build `bvmul(x, y, z)` under
`--horn-bv2-simplify`. Bitwuzla's encoding is the right one there.
**To resume:** log the simplified terms (`-log=opsem.simplify`) on tests
with symbolic `memset`/`memcpy` lengths; look for `bvmul` with three or
more arguments; then build a small C program where dropping a factor
changes the answer.
**Effort estimate:** ~1-2 hours
**References:** journal/2026-11/2026-11-08-verification-of-steps-1.1-1.4.md,
journal/2026-11/2026-11-10-verification-tools.md

## Make sure the Bitwuzla header comes from the library's installation
**Status:** parked 2026-11-08
**Context:** `include_directories(${BITWUZLA_INCLUDE_DIR})` comes after
the GMP, Z3 and Yices include directories. If one of those also held a
different `bitwuzla/` header, SeaHorn would compile against it but link
the library FindBitwuzla checked, and a renumbered `Kind` enum would
swap operators silently. Not the case on this Mac.
**Why parked:** only a suspicion. `include_directories(BEFORE ...)` would
fix it but could shadow other headers when Bitwuzla lives in a shared
prefix such as `/usr/local`.
**To resume:** consider a configure-time check that no other include
directory of SeaHorn has `bitwuzla/cpp/bitwuzla.h`, or add the directory
`BEFORE` only to the targets that use Bitwuzla. Matters most for plan 4.3
(Linux CI).
**Effort estimate:** ~1 hour
**References:** journal/2026-11/2026-11-08-verification-of-steps-1.1-1.4.md

## CI follow-ups after seahorn PR #614
**Status:** parked 2026-11-10
**Context:** #614 was merged on 2026-11-10 (`e4ce011c`). The whole review
found three loose ends:
- our fork's `dev18` is 72 commits behind seahorn's, so the fix has not
  run on `MidVC`, and the draft PR #1 still fails on the mixed-case image
  name;
- `buildpack-deps.yml` still uses the mixed-case owner, so a fork with
  capitals cannot publish its own image;
- the fallback notice says "not found" for any error of
  `docker manifest inspect`.

Also: CI never builds Bitwuzla (neither image has it; `units_bitwuzla` is
not built), so CI says nothing about our code.
**Why parked:** syncing the fork and a follow-up PR are outward-facing; the
user decides.
**To resume:**
1. Sync `MidVC/seahorn` `dev18` with upstream, and rerun the draft PR's
   CI.
2. Optionally, a PR to `dev18` that lowercases the owner in
   `buildpack-deps.yml` and prints the inspect error in the notice.
3. For plan 4.3: install Bitwuzla in the image used for our branch, and
   build and run `units_bitwuzla`.

**Effort estimate:** ~30 min for 1-2; 4.3 is larger
**References:** journal/2026-11/2026-11-10-ci-fork-buildpack-image.md,
journal/2026-11/2026-11-10-whole-review-of-unreviewed-features.md

## FindBitwuzla: run a test program that throws, pin the version
**Status:** parked 2026-11-10
**Context:** FindBitwuzla's check only compiles and links a program that
throws nothing (`check_cxx_source_compiles`). It runs before
`LLVM_CXXFLAGS`/`LLVM_LDFLAGS` are added (`CMakeLists.txt:201,256-257`).
A reviewer probe says a libc++ mismatch then passes the check, and every
Bitwuzla exception aborts SeaHorn; not reproduced by me. Also:
- `find_package(Bitwuzla 0.9)` accepts any later version, while the array
  guards are argued from 0.9.1's source;
- the "shared library first" order and the "version unknown" branch have
  no detection case.

**Why parked:** our build links the system libc++ on both sides; not a
risk for the current work.
**To resume:**
1. Make the test program throw and catch a `bitwuzla::Exception` (e.g.
   `assert_formula` of a bit-vector term), use `check_cxx_source_runs`,
   and move the check after the LLVM flags.
2. Pin 0.9.1 (`EXACT`), or make a new version rerun the fuzzer.
3. Add detection cases: a prefix with both `.a` and `.dylib`; a broken
   library with a header and no `.pc`.

**Effort estimate:** ~half-day (the 27 detection cases must still pass)
**References:** journal/2026-11/2026-11-10-whole-review-of-unreviewed-features.md

## Formula check: Debug builds, log order, names the encoders treat differently
**Status:** parked 2026-11-10
**Context:** Limits of `--horn-bw-check-encoding` found by the whole review:
- SeaHorn's Z3 encoder asserts `in_width < out_width` for extensions, and
  our encoder accepts the same width, so a Debug build aborts in the check
  (and in a Debug `units_bitwuzla`);
- `add()` runs the check before `assert_formula`, so a non-Bool assertion
  is logged `SAME` and then `NOT-ENCODED` (SeaHorn never adds one);
- two constants with the same name and sort are one constant for Z3, two
  for Bitwuzla (UNCHECKED in the check);
- the fuzzer leaves out the n-ary forms where the encoders differ.

**Why parked:** none affects the answers or the counts in our runs (Release
builds, Bool assertions only).
**To resume:**
1. Move `checkEncoding` after `assert_formula`.
2. Under `#ifndef NDEBUG`, have `notForZ3` refuse same-width extensions.
3. Decide whether to check n-ary forms against a nested binary encoding.

**Effort estimate:** ~1-2 hours, with tests and mutants
**References:** journal/2026-11/2026-11-10-whole-review-of-unreviewed-features.md

## Examples that exercise more than the optimizer leaves
**Status:** parked 2026-11-10
**Context:** In the final bitcode the examples lose operations:
- `divshift*.c` have no `urem`, `srem` or `shl`;
- `inc*.c` have no addition.

Other gaps:
- `overflow.c` violates only the signed addition;
- `branch.c` has no `unsat` counterpart;
- memory is tested with 4-byte accesses only, and `mem.c`'s load tests the
  byte position in a word only when the model puts `i` at an odd index.

Every operator is checked by the unit tests and the fuzzer; the examples
are end-to-end smoke tests.
**Why parked:** found by the whole review; not needed to trust the
operators.
**To resume:**
1. Write examples where `%` has no `/` next to it, and where a shift
   survives.
2. Add a `branch_safe.c`, an unsigned-multiplication overflow, and memory
   with 1- and 8-byte accesses.
3. Check the bitcode with `--keep-temps` and `llvm-dis`.

**Effort estimate:** ~1-2 hours
**References:** journal/2026-11/2026-11-10-whole-review-of-unreviewed-features.md

## Models of lambda-mode programs whose memory meets at a PHI
**Status:** parked 2026-11-12
**Context:** Since plan 1.7, while an assertion has a quantifier the model
gives no values at all. Reading a value can make Bitwuzla 0.9.1 solve again
when a quantifier is outside the assertions (`solver_engine.cpp:236-264`),
so values might come from two models. In lambda mode with the default PHI
encoding, every memory PHI is a pointwise forall. Such a program gets no
counterexample values, and its harness does not reach the error
(`memphi_lambda.c`; criterion E2 of 1.7 fails there). The answer is not
affected.

A precise alternative: every `solve()` raises the statistic
`solver::bv::num_checks` (`bv_solver.cpp:109`, `solver_engine.cpp:60-90`).
Read it after the check and around each `get_value`. If it changed, refuse
that value and every later one of this model (bump the generation). Values
read before are from one model. It depends on Bitwuzla's internal
statistic name, so it should fall back to the current guard if the name is
missing.
**Why parked:** it trades the simple guard for one that depends on
Bitwuzla's internals; the user decides.
**To resume:**
1. Implement the check in `eval_in_model`, with the fallback.
2. Test that a probe17b-style definition refuses later values.
3. Run `memphi_lambda.c` through `check_traces.py`, and remove its
   `// Known: no smt-bw counterexample values` line (the script reports a
   marker that is out of date as a failure).
4. Write mutants for the new lines.

**Effort estimate:** ~half-day with the verification rules
**References:** journal/2026-11/2026-11-12-step-1.7-lambdas-and-binders.md

## The formula check is quadratic on terms with binders
**Status:** parked 2026-11-12
**Context:** `printWithLets` calls `substitute_term` on every closed
subterm, and Bitwuzla walks the whole sub-DAG each time. A chain of 4000
nodes takes 3 s (review of 1.7). Only `--horn-bw-check-encoding` is
affected, a testing option. The opsem/opsem2 runs were fine.
**Why parked:** performance only, of a testing tool.
**To resume:** build the shallow node directly with `mk_term(kind, named
children, indices)` (and `mk_const_array` for a constant array). Keep
`substitute_term` only for binder nodes, or memoize it.
**Effort estimate:** ~1-2 hours with tests and mutants
**References:** journal/2026-11/2026-11-12-step-1.7-lambdas-and-binders.md

## Decode lambda values in models
**Status:** parked 2026-11-12
**Context:** A function (lambda) term gets `nondet` from the Bitwuzla
model. Z3's model gives lambda-mode memory as `store(... const-array ...)`.
`get_value` of a lambda over constants returns the lambda itself, not a
value, so decoding needs either an expansion over the indices that matter
or converting store-shaped lambdas to arrays.
**Why parked:** no caller needs it yet. Harnesses read only the nondet
calls' values, and in lambda mode the memory registers that are arrays
still decode.
**To resume:** for SeaHorn's store-shaped lambdas
(`lambda x. ite(x = p, v, m(x))` down to `lambda x. A[x]`), evaluate the
array term `store(A, p, v)` instead.
**Effort estimate:** ~half-day
**References:** journal/2026-11/2026-11-12-step-1.7-lambdas-and-binders.md

## Unknown after an earlier const-array equality, with unsat assumptions on
**Status:** parked 2026-11-18
**Context:** In the 1.8 scripts fuzzer, about 1 check in 15,000 answers
`unknown` with neither a quantifier nor a const-array equality in it. Each
followed an earlier check in the same Bitwuzla instance that met a
const-array equality (Bitwuzla 0.9.1: "Equality over constant arrays not
fully supported yet"), with PRODUCE_UNSAT_ASSUMPTIONS on. A fresh adapter
answers `sat`. Safe, but a loss of completeness, and Path BMC's MUC runs
many checks on one instance.
**Why parked:** rare, safe, and not reproduced by a small probe
(`probe18f`); the step's criteria came first.
**To resume:** replay seed 3 script 1130 (`BITWUZLA_FUZZ_TRACE=1
BITWUZLA_FUZZ_SEED=3 BITWUZLA_FUZZ_N=1131`) as a standalone Bitwuzla
program: the assertions, then the checks in order. Shrink it until the
carry-over goes, then read `src/solver/array/array_solver.cpp`
(`check_access` caches accesses before it throws `Unsupported`). Options:
report upstream; or, in the adapter, after an `unknown` with unsat
assumptions on, retry once on a new instance.
**Effort estimate:** ~half-day
**References:** journal/2026-11/2026-11-18-step-1.8-rest-of-the-interface.md

## SeaHorn opsem builds `bvult` over two Bools for `icmp ult i1`
**Status:** parked 2026-11-19
**Context:** In 4 of 2000 random programs (plan 1.10), SeaHorn's opsem
encoded `icmp ult i1 %a, %b` as `bvult` of two Bool terms, which is
ill-sorted. With `smt-z3`, seahorn crashes inside Z3 (`Z3_mk_and` →
`ast_manager::check_args`). With `smt-bw`, it answers `unknown` (the
adapter refuses the term). An 8-line C reproducer is in the journal entry.
Neither solver gives a wrong answer. Upstream SeaHorn would want to know.
**Why parked:** reporting upstream is the user's decision (an outward-facing
action); the fix is in opsem, not in the Bitwuzla backend.
**To resume:**
1. Find where opsem handles `ICmpInst` on `i1` (likely `BvOpSem2.cc`, the
   `icmp` visitor), and confirm it calls the bit-vector comparison on Bool
   operands.
2. Check whether `dev18` upstream still has it.
3. With the user's approval, open an issue on seahorn/seahorn with the
   reproducer, or a PR that converts the operands (`ite(b, 1, 0)` as `bv1`)
   or compares Bools directly (`ult(a, b)` = `!a && b`).
**Effort estimate:** ~1 hour for the issue; ~half-day for a tested fix.
**References:** journal/2026-11/2026-11-19-steps-1.9-1.10-regression-and-soundness.md

## SeaHorn's front end names things differently from run to run
**Status:** parked 2026-11-19
**Context:** On some tests (bmc floppy/kbfiltr, mcfuzz issue_39), two runs
of the same command with the same solver write `-o` formulas that differ
in their constants' names (e.g. `main@_534_0` vs
`main@verifier.error.split_0`), so Z3 cannot prove them equal by name. The
answers are the same. opsem/opsem2 are deterministic. It blocks the 1.8
"equal to smt-z3's file" check on those suites (they run with
`SKIP_EQUIV=1`), and could make bug reports harder to reproduce.
**Why parked:** not in the Bitwuzla backend; the encoding is checked
in-process instead (formula check).
**To resume:** find the source of the difference (hash-ordered containers
in sea-dsa or the cut-point/naming passes are the usual suspects): run
`sea bpf ... -O3 --bmc=mono --inline` twice on
`test/bmc/floppy_simpl3_false-unreach-call_true-termination.cil.c` with
`--save-temps` and diff the intermediate `.bc` files to find the first pass
whose output differs.
**Effort estimate:** ~half-day.
**References:** journal/2026-11/2026-11-19-steps-1.9-1.10-regression-and-soundness.md

## Bitwuzla takes 4261 s on a random program Z3 solves in 3 s
**Status:** parked 2026-11-19
**Context:** `verify_all`'s random row (seed `verify`), program p0046:
default memory, arrays, -O0, one input; truth `sat`. Rerun alone (no
limit, no formula check, `4ebc4f98`, Bitwuzla 0.9.1 with default
options): Z3 3 s, Bitwuzla 4261 s, both `sat`. Within the 120 s limit it
counts as `unknown`, a safe failure, so soundness is not affected. It is the
only such case in 4500 programs. Program:
`$SEAHORN_BUILDS/results/verify-2026-11-19-0440-4ebc4f98/random/progs/p0046.c`.
**Why parked:** steps 1.9/1.10 are about correctness; speed is Phase 3
(3.1, the configuration study).
**To resume:** write the formula with `-o`; time the standalone
`bitwuzla` on it with other options (preprocessing passes, `--abstraction`,
the SAT solver), and Z3 on the same file; look at which part of the
program (64-bit multiplication or division?) makes it hard. Use it as a
benchmark in 3.1.
**Effort estimate:** ~1-2 hours
**References:** `journal/2026-11/2026-11-19-steps-1.9-1.10-regression-and-soundness.md` (V1)
