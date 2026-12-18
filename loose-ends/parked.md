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
**Progress 2026-12-01:** upstream `5373d078` (2026-11-24) builds the
   adapter with Yices >= 2.7, and is merged into our branch, so (b) below
   is done upstream. Not tried here.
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
**Status:** parked 2026-11-08; reproduced and filed upstream 2026-11-26 as
https://github.com/seahorn/seahorn/issues/622
(journal/2026-11/2026-11-26-nary-bvmul-dropped-by-simplifier.md).
**Closed 2026-12-01:** fixed upstream in `84714fbb` (2026-11-29), merged
into our branch (journal/2026-12/2026-12-01-upstream-622-fix-merged.md).
**Answer (2026-11-26):** yes, and worse. Under `--horn-bv2-simplify` (set
in `vcc.yaml`) the factor is dropped inside opsem's simplifier, which
marshals through the same `ExprToZ`. Two safe 3-factor programs answer
`sat` with `z3`, `smt-z3` and `smt-bw`. The formula check cannot see
this, because both solvers get the same wrong formula.
**Context:** Z3's encoder keeps only the first two arguments of `bvmul`,
`bvxor`, `bvsub`, the divisions and more (`ExprToZ.def:217-259`). Opsem
sends non-memory terms through Z3's simplifier and back by default
(`--horn-bv2-simplify-nonmem`, `BvOpSem2.cc:144,2917`), and Z3 flattens
`bvmul`. If a 3-argument `bvmul` reaches the solver, `smt-z3` would drop a
factor and could answer wrongly. [SUPERSEDED → journal/2026-11/2026-11-26-nary-bvmul-dropped-by-simplifier.md]
Bitwuzla encodes it correctly, so the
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
**To resume (2026-11-26):** the C reproducer is done (in #622). What's
left:
- watch #622 for the maintainers' answer;
- if they want a fix: in `ExprToZ.def`, fold `BMUL`, `BXOR` and Bool
  `XOR`, and assert arity 2 for the rest; add a lit test from `mul3.c`;
- check whether the default `--horn-bv2-simplify-nonmem` paths
  (memset/memcpy lengths, `isDereferenceable`) can trigger it.
**Effort estimate:** fix + lit test ~1-2 hours
**References:** journal/2026-11/2026-11-08-verification-of-steps-1.1-1.4.md,
journal/2026-11/2026-11-10-verification-tools.md,
journal/2026-11/2026-11-26-nary-bvmul-dropped-by-simplifier.md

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
**Status** Resolved locally in 3.6 at `1f921f24` on `bitwuzla-support`.

[SUPERSEDED → 2026-12-17-step-3.6-quantified-bv.md] Bitwuzla 0.9.1
prepares the model before returning sat. Reading eligible terms needs
no private solver counter. The original proposal and rationale are in
`2026-12-18-lambda-model-proposal-superseded.md`.

[OBS 2026-12-18] All 22 traces replayed, including `memphi_lambda.c`.
See `2026-12-18-phase-3-verification.md`. Decoding lambda values
themselves remains a separate entry below.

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

## Path BMC's MUC ends the search when its check answers `unknown`
**Status:** parked 2026-11-24 (plan 2.4 is not planned)
**Context:** found by the review of 1.8, in upstream code that we didn't
change. `MucWithAssumptions::unsat_core` (`seahorn/lib/seahorn/PathBmcMuc.cc:12-33`)
takes a core only after `unsat`. After `unknown`, the core is empty. An empty
generalized path makes the blocking clause `false` (`PathBmc.cc:1399-1403`,
"Trivially unsat"), which ends the search: paths not yet checked are never
checked, and the result can say "no bug" wrongly. Z3 can hit it too (on a
timeout); Bitwuzla would hit it more often (unsat assumptions turned on,
the adapter's `unknown`s).
**Why parked:** Path BMC isn't planned for Bitwuzla (the professor: it never
worked well enough). It's a SeaHorn bug either way.
**To resume:** if the result isn't `unsat`, fall back to the whole path
formula as the core. A small upstream fix; report it with the `icmp i1` bug
if the user wants.
**Effort estimate:** ~1 hour, with a test that forces `unknown`
**References:** `journal/2026-11/2026-11-18-step-1.8-rest-of-the-interface.md`;
plan 2.4

## Path BMC's `--horn-bmc-smt-outdir` would lose a Bitwuzla counterexample
**Status:** parked 2026-11-24 (plan 2.4 is not planned)
**Context:** after a `sat` path, Path BMC takes the model
(`PathBmc.cc:965-969`) and then `toSmtLib` resets the same solver
(`:1134-1140`). Z3's models survive a reset; a Bitwuzla model is valid only
until the solver changes, so it would then give `nondet`. This only matters
if Path BMC ever runs with Bitwuzla.
**Why parked:** Path BMC isn't planned (plan 2.4).
**To resume:** dump the formula before taking the model, or copy the
values first.
**Effort estimate:** ~30 min
**References:** plan 2.4 ("From 1.5", "From 1.8")

## Z3 4.8.9 (upstream CI's Z3) gets signed multiplication overflow wrong
**Status:** parked 2026-11-24
**Context:** in a CI trial (fork PR MidVC/seahorn#2, run 45490006022),
`units_bitwuzla`'s test "overflow predicates agree with z3 and with
arithmetic" found 135 cases where Z3 4.8.9's `bvsmul_no_overflow`
disagrees with exact arithmetic, at widths 1 to 4 (e.g. width 1, −1 × −1).
Z3 5.1.0 has none. Upstream's CI image (`buildpack-deps-seahorn`, Z3 4.8.9)
runs SeaHorn's `smt-z3` with it, so programs that check signed
multiplication overflow (`llvm.smul.with.overflow`) may get wrong answers
there. Not checked: whether wider bit-vectors (32, 64) are affected.
**Why parked:** not our code; the Bitwuzla CI job uses Z3 5.1.0.
**To resume:** run the same exhaustive comparison at widths 8 to 64 with
random values against Z3 4.8.9 (CI image); if wrong there too, write a
small C program that SeaHorn's opsem answers wrongly with `smt-z3` in that
image, and tell upstream (the user decides).
**Effort estimate:** ~1 hour
**References:** `journal/2026-11/2026-11-24-ci-runs-bitwuzla-tests.md`
(step 2)

## Four planted bugs are caught only by random tests
**Status:** parked 2026-11-24
**Context:** after the generator fix (`uniformBelow`, commit 341ec455),
`interface: assumed narrow guard not cleared` stopped being caught: only the
random scripts had caught it, by luck of the seed. A fixed test now catches
it (journal 2026-11-24-ci-runs-bitwuzla-tests.md, step 6). In that run
(`verify-2026-11-24-2019-ed40fa9f+1-changed-files/mutation.log`) four more
are KILLED only by `random formulas agree with z3` or `random scopes,
assumptions and cores agree with z3`: `check2: asserts eq not differ`,
`lambdas: exists encoded as forall`, `interface: core in Bitwuzla order`,
`interface2: reset keeps cores flag`. A change of seed, generator or
weights could let any of them survive.
**Why parked:** the CI work came first; the user decides whether this goes
in the same PR commit.
**To resume:** for each, read the mutant in `scratch/mutate_bitwuzla.py`,
add a fixed check to the closest test case in `units/units_bitwuzla.cpp`,
then `python3 scratch/mutate_bitwuzla.py build '<name>'` must say KILLED by
that test case; then `verify_all.sh --mutation`.
**Effort estimate:** ~1 hour, plus a ~2 hour `verify_all`.
**References:** journal/2026-11/2026-11-24-ci-runs-bitwuzla-tests.md

## SeaHorn opsem treats a pointer as a bit-vector in vector element operations
**Status:** parked 2026-11-27
**Context:** found by the review of plan 2.1. Under a struct memory model
(`--horn-bv2-widemem`, `-extra-widemem`, `-fatmem`), a pointer register is a
struct, but `insertelement`/`extractelement` on `<2 x ptr>`
(`BvOpSem2.cc:2084-2185`) treat it as a bit-vector and build `extract-value`
of a bit-vector. `smt-z3` exits with "Not convertable to Z3: struct(...)"
(rc 1); `smt-bw` refuses the assertion and answers `unknown`. Default model:
both sat. Reproducer: `scratch/memmodels/vec2.ll` (now checked by
`verify_all`'s memmodels row). A latent second source: `SymStore::read`
(`SymStore.cc:109-125`) has no struct case, unlike `havoc`.
**Why parked:** a SeaHorn bug, not the Bitwuzla backend's; Bitwuzla fails
safe on it. Reporting upstream is the user's decision.
**To resume:** in `BvOpSem2.cc`'s vector element operations, handle a
pointer element through the memory manager (its struct fields) instead of
as raw bits; then `vec2.ll` should answer sat under each option with both
solvers. Check whether C code compiled with vectorization can produce
`<N x ptr>` at all (the `-O3` pipeline with `--vectorize-slp=false`).
**Effort estimate:** ~half-day to a day
**References:** journal/2026-11/2026-11-26-step-2.1-struct-memory-models.md (Review, R3)

## A hard time limit for every Bitwuzla check, not only quantified ones
**Status:** parked 2026-11-27
**Context:** plan 2.2's `set_timeout` relies on Bitwuzla's terminator for
quantifier-free checks; Bitwuzla 0.9.1 looks at it only between
preprocessing rounds, at the start of bit-vector solving and in CaDiCaL,
so one long preprocessing pass or bit-blasting step overruns it: the review
of 2.2 found a quantifier-free formula that answered `unknown` 19.6 s past a
200 ms limit (`lam18.smt2`, in the session scratchpad of 2026-11-27; nested
`define-fun`s over `x*x+1`). Quantified checks already run in a child
process killed at the deadline.
**Why parked:** a hard bound for every check means a child for every
limited check, and a re-run in the parent for the model and core: about
twice the time of every check that finishes. The user decides.
**To resume:** (a) send every limited check through `finishesInTime`
(one condition in `solve()`); or (b) lazier: the child's sat/unsat is the
answer, and the parent re-runs only when `get_model()` or `unsat_core()` is
asked for that generation (mono BMC asks only with `--cex`/`--log=cex`).
Either way: a unit test on `lam18`, and the fuzzer under short limits. Also
check whether Bitwuzla 0.10/0.11 look at the terminator inside passes.
**Effort estimate:** (a) ~1 hour; (b) ~half-day
**References:** journal/2026-11/2026-11-26-step-2.2-time-limit.md (Review, V1)

## Z3 5.1.0: wrong model after a check cancelled by `:timeout`
**Status** Parked 2026-12-01 as E2 in `URA/OPEN_PROBLEMS.md`.
[OBS 2026-12-01] **Context** After an unscoped timeout, Z3 alone gave
a bad model on a sat retry in 8–16 of 100 processes under load. There
were zero with a prior push and zero wrong answers on the unsat case.
The unit test failed in 4/30 runs with 20 busy loops on 10 cores.
Mono BMC normally checks once. The path engine may retry.
[FACT] **Why parked** Local `0e1c21af` keeps the retry answer check
and skips the immediate model check only for Z3 5.1.0 after a 1 ms
unscoped timeout. Both solvers still check models after pop. The
underlying solver issue and any upstream report remain open.
**To resume** Run `repro2.cpp` and `matrix.sh` from
`$SEAHORN_BUILDS/results/z3-cancel-model-2026-12-01/` against the
current Z3 release. Check for an existing report.
[HYP] **Effort estimate** About an hour for a reproduction and report.
**References** “Load check before pushing” in `2026-11-26-step-2.2-time-limit.md`
and “Z3 retry after a timeout” in `2026-12-18-phase-3-verification.md`.

## Floating-point scope for SeaHorn (3.7)
**Status** Deferred by request on 2026-12-17 after the survey.
[FACT] **Context** Arithmetic, comparisons and conversions already
lose information or fail before reaching the solver. See the survey
for the instruction paths and two examples.
[OPEN] **Why parked** The professor and project lead have yet to
choose the scope. No implementation has started.
**To resume** Review full support, a conservative fallback and a
Bitwuzla-only implementation. Agree on the behavior of both solvers
and the acceptance tests before using the draft criteria.
[HYP] **Effort estimate** Several weeks for full support or about a
day for the fallback. The Bitwuzla-only option has no estimate yet.
**References** `2026-12-17-step-3.7-floating-point-survey.md`.

## Compare incremental BMC and restarts on matched inputs (4.2)
**Status** Parked 2026-12-18 for the evaluation phase.
[OBS 2026-12-18] **Context** Six inconclusive bounds account for most
of the observed time difference. The random cases alternate modes.
The paired enumeration checks completeness on small transition systems.
[OPEN] **Why parked** The 3.8 correctness checks omit some work from
the per-bound timers and cannot establish end-to-end speedups.
**To resume** Run both modes and a fresh solver on each input with
the same bound and budget. Record elapsed time, front-end discharges
and timeouts separately for each solver. Compare decided pairs too.
[HYP] **Effort estimate** Half a day for a pilot.
**References** `2026-12-17-step-3.8-incremental-bmc.md` and
“Interpreting the timing comparison” in `2026-12-18-phase-3-verification.md`.
