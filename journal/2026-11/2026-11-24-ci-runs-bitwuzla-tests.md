# CI runs the Bitwuzla tests (PR seahorn/seahorn#618)

The user asked on 2026-11-24 that the PR's CI build Bitwuzla and run its
tests. Until now, CI had no Bitwuzla, so it only showed that SeaHorn still
builds without it.

## What CI looks like (read before planning)

[FACT] `.github/workflows/test-seahorn-docker.yml` on upstream `dev18`
(`67474bf6`):
- `docker/build_seahorn.sh` runs in the buildpack image
  (`ghcr.io/seahorn/buildpack-deps-seahorn:jammy-llvm18`, Ubuntu 22.04,
  clang 18, Z3 4.8.9, ccache), with the source tree mounted. It builds,
  installs into `build/run`, runs `units_z3`/`units_yices2`, and packages
  a tarball.
- A second image is built from the tarball, and every lit suite runs there.
- A run takes about 7 minutes (ccache).

[FACT] Bitwuzla 0.9.1 requires GMP ≥ 6.3 and MPFR ≥ 4.2.1, with no
fallback (`src/meson.build:9-16` of the 0.9.1 source). Ubuntu 22.04 has GMP
6.2.1 and MPFR 4.1.0. `FindBitwuzla.cmake` accepts only a shared Bitwuzla,
which is not installed with SeaHorn, so the tarball has no Bitwuzla.

## Plan

1. Bring the branch up to date: merge upstream `dev18` (79 commits; no
   conflicts) so the PR's workflow file is upstream's current one.
2. `docker/build_seahorn.sh`: if `BITWUZLA_VERSION` is set, build GMP
   6.3.0, MPFR 4.2.1 and Bitwuzla into one prefix (kept if already there,
   so CI can cache it), build SeaHorn with `BITWUZLA_HOME` (required), and
   run `units_bitwuzla`. Without `BITWUZLA_VERSION`, nothing changes (the
   release image uses the same script).
3. The workflow sets `BITWUZLA_VERSION=0.9.1`, caches the prefix, and runs
   opsem/opsem2 with `--horn-bmc-solver=smt-bw` in the build image, from
   `build/run` (the tarball's image has no Bitwuzla).
4. Try it on a draft PR inside the fork first, then push to #618.

## Pass criteria (written before the code)

- C1. CI builds GMP, MPFR (downloads checked against SHA-256) and Bitwuzla
  0.9.1 (pinned commit), and SeaHorn with Bitwuzla required. A step fails
  unless `seahorn --version` prints "Bitwuzla version 0.9.1".
- C2. CI runs `units_bitwuzla` at its default size: every test case
  passes. CI's Z3 is 4.8.9 (5.1.0 here); a failure caused by it is
  investigated and reported, not hidden.
- C3. CI runs opsem and opsem2 with `smt-bw`: opsem2 all pass; opsem all
  pass except the 2 calloc tests, left out by name (Bitwuzla 0.9.1 answers
  `unknown` on constant-array equality, 1.6), and the 1 expected failure.
- C4. Negative control: with a planted encoder bug (`BvOpKind::BADD ->
  BV_XOR`, from `mutate_bitwuzla.py`) pushed to a test PR on the fork, the
  CI job fails in a Bitwuzla step.
- C5. Every existing CI step still runs and passes; without
  `BITWUZLA_VERSION`, `build_seahorn.sh` does what it did.
- C6. After the merge of upstream `dev18`, locally: the build, `units_bitwuzla`
  49/49, opsem/opsem2 with `smt-bw` as before (123 + 1 expected failure +
  2 `unknown`; 50/50).
- C7. A fresh agent reviews the CI diff before it goes to #618; each finding
  is checked before acting.

## Step 1: the merge, checked locally (C6)

[OBS 2026-11-24] Merged upstream `dev18` (`67474bf6`) into the branch
(merge `09eee7f6`, no conflicts). The first local build failed: upstream's
new `SeaMlirExport.cc` needs a newer sea-dsa than the local clone. CI
clones it fresh each run; locally `sea-dsa` and `llvm-seahorn` were
fast-forwarded to their `dev18` (`1e33f16`, `9225814`).

`verify_all` on the merge (`verify-2026-11-24-1616-09eee7f6`):
- PASS: build, units 49/49, examples, traces, cex, answers (296 RUN lines
  the same as `smt-z3`, 2 `unknown`, 0 different; opsem now has 130 tests:
  127 + 1 expected failure + the 2 calloc), formulas (3138 `SAME`), smtlib,
  random (300 programs, 0 wrong).
- FAIL: `suites` and `selfcheck`. Not the adapter: upstream added `bmc`
  tests (33 → 87 RUN lines) that are not BMC runs with a solver (`sea pp`,
  `sea pf`, `seahorn --oll`, the new sea-mlir engine). My tools assumed
  every `sea` command there was one:
  - the guard counted them as missing the solver option;
  - `-o` was added to `sea pp … -o x.ll`, so the `.smt2` file got LLVM IR,
    which neither binary reads (13 self-check "failures").

  Fixed: `rerun_lit_tests.py` gets `SOLVER_RUNS_ONLY=1` (only commands with
  `--horn-bmc-solver=`, not the sea-mlir engine), used by the suites rows;
  the patcher skips sea-mlir lines; the guard counts BMC commands only
  (`sea bpf|fpf`, or seahorn with `--horn-bmc`). On the same logs it
  counts mcfuzz 73, memssa 4, gsa 1, bmc 37 BMC commands, all with the
  option.

## Step 2: first CI trial (fork PR MidVC/seahorn#2)

[OBS 2026-11-24] Design 1 (Bitwuzla in the existing `test` job, Z3 4.8.9):
- GMP, MPFR and Bitwuzla built in CI (17 min with the SeaHorn build), and
  `seahorn --version` printed "Bitwuzla version 0.9.1".
- **The library check caught a real problem:** Meson installed Bitwuzla
  into `lib/x86_64-linux-gnu`, GMP and MPFR into `lib`, so `seahorn` loaded
  Ubuntu's GMP 6.2.1 and MPFR 4.1.0. Fixed: Bitwuzla's libdir is `lib`.
- **`units_bitwuzla`: 43 of 49 test cases passed, 6 failed.** The log shows
  two Z3 4.8.9 causes; whether they explain every failure (also `UNDECIDED`
  verdicts, 8 "bad" models, fewer lambda formulas checked) is tested by
  the next run, with another Z3:
  - its SMT-LIB parser does not know the overflow predicates (`bvsaddo`,
    `bvumulo`, `bvsmulo`, `bvssubo`, `bvusubo`, `bvuaddo`): 154 formula
    checks `UNCHECKED`, 132 printed files "not read";
  - **its `bvsmul_no_overflow` is wrong**: 135 wrong answers at widths 1
    to 4 (e.g. width 1, −1 × −1). SeaHorn's `smt-z3` in upstream CI uses
    this Z3.
- Also: the package's `seahorn` would need Bitwuzla where the test
  container has none.

Design 2 (after the trial): a separate CI job, `bitwuzla`, that builds
SeaHorn with **Z3 4.14.1** (the newest release built for glibc 2.35;
5.1.0's needs 2.39) and Bitwuzla, runs `units_bitwuzla`, and runs
opsem/opsem2 with `smt-bw` from the install tree. The `test` job is
exactly upstream's. No CMake change is needed. (A local check of Z3
4.14.1's overflow predicates was blocked by the sandbox, because it meant
running a downloaded binary; the CI run is the check.)

## Step 3: more CI trials

[OBS 2026-11-24] Trial 2 (separate job, Z3 4.14.1 release):
- the `test` job passes, unchanged (C5);
- in the `bitwuzla` job, upstream's own `units_z3` failed first: it compares
  Z3's simplifier output exactly, which changed after 4.8.9. Not ours: the
  `test` job runs it with its pinned Z3. `build_seahorn.sh` now takes
  `UNITS`; the `bitwuzla` job runs `units_bitwuzla` only.

[OBS 2026-11-24] Trial 3 (`units_bitwuzla` with Z3 4.14.1): the library
check passes (Bitwuzla, GMP and MPFR all from the prefix); 46 of 49 test
cases pass. The 3 failures:
- Z3 4.14.1 gives up where 5.1.0 decides: "incomplete (theory array)" on
  2 encoding checks; `unknown` on 12 plain checks (scripts 67 and 291);
  `UNCHECKED` on 3 hand-written lambda checks;
- **one is ours, in the test code:** the generator's mix check counted 144
  formulas with lambdas, 150 expected, with both Z3 versions. Cause:
  `std::uniform_int_distribution` is left to the standard library, so
  libstdc++ (Linux) and libc++ (macOS) drew different formulas from the
  same seed. Fixed in the test (commit "draw the same random formulas on
  every platform"): a rejection sampler over `mt19937`, whose output the
  standard fixes. Locally, with the new formulas: 49/49 at the default
  size and at `verify_all`'s (2000 scripts: 13,665 checks, 0
  disagreements, 0 bad cores or models).

So the tests need the Z3 the local evidence uses, 5.1.0, rather than looser
tests. Its Linux release needs glibc 2.39 (the image has 2.35), so CI
builds it from source, pinned by commit `0b6cdcdb`, cached by version.

[OBS 2026-11-24] Trial 4: Z3 5.1.0 does not compile in the image: it uses
C++20's `<format>` (since 4.15.8; 4.15.4 does not), which needs libstdc++
13; Ubuntu 22.04 has 12. The `bitwuzla` job now installs libstdc++ 13
from `ppa:ubuntu-toolchain-r/test`, and keeps the build container as an
image for its test steps (seahorn then needs that runtime too).

## Step 4: CI passes with Z3 5.1.0; the negative control

[OBS 2026-11-24] Trial 5 (`fe3f7f44` on fork PR #2): **both jobs pass.**
From the `bitwuzla` job's log:
- clang used GCC 13's libstdc++; `seahorn --version` prints "Bitwuzla
  version 0.9.1"; all six Bitwuzla, GMP and MPFR libraries load from
  `/opt/bitwuzla-0.9.1/lib` (C1);
- `units_bitwuzla` against Z3 5.1.0: **49 of 49** (C2);
- opsem with `smt-bw`: 130 tests, 2 left out (calloc), 127 pass, 1
  expected failure; 240 seahorn commands, 238 with `--horn-bmc-solver=smt-bw`
  (the other 2 are `nham.1.ll`, which only encodes). opsem2: 50 of 50 (C3);
- the `test` job: unchanged and passing (C5).

[OBS 2026-11-24] **C4, negative control:** the planted bug `BADD -> BV_XOR`
(in `MarshalBitwuzla.cc`), pushed to the fork's test PR, **turned the
`bitwuzla` job red** in its build step: `units_bitwuzla` failed 4 test
cases (e.g. 28 disagreements with Z3 on the bit-vector operators,
`x + 1 - 1 = x` no longer valid). The branch was then put back.

## Step 5: fresh review of the CI change (C7)

[OBS 2026-11-24] A new agent reviewed the two commits against the goal (it
did not see my conclusions). Each finding checked:
1. **The solver-option check could not fail** (confirmed):
   `test/opsem/lit.cfg:28` prints "Passing extra opsem command line args:
   --horn-bmc-solver=smt-bw" before any test, which my `grep -q` matched.
   Fixed: the step counts the commands that solve (`seahorn … --horn-solve`,
   `sea bpf|fpf`) and fails unless all carry the option. On the passing
   run's logs: opsem 238 of 238, opsem2 55 of 55; on a copy with one option
   removed it fails.
2. **A hung test would pass** (confirmed in lit's `run.py`): tests still
   running at `--max-time` are marked SKIPPED, not a failure. Fixed: any
   "Skipped" in lit's summary fails the step (tried on a doctored log).
3. **The PPA floats** (confirmed by the log): `libstdc++-13-dev
   13.4.0-6ubuntu1~22~ppa2`, but the runtime `libstdc++6` became a GCC 16
   snapshot (`16-20260315-1ubuntu1~22~ppa1`), not pinned, from a third
   party. Changed: the versions are logged each run. Not solved: pinning
   would break when the PPA deletes old versions; the clean fix is an
   Ubuntu 24.04 image for this job (glibc 2.39 for Z3's release, GMP 6.3,
   MPFR 4.2.1 in the archive). Left to the user.
4. Caches were saved only when the job passed (a red run rebuilt Z3, 21
   min). Fixed: restore and save are separate; a prefix is saved as soon as
   its `.complete-<version>` marker exists.
5. Cache keys: Z3's changes only with its `-r` suffix (documented); noted.
6. calloc.01/02 are left out entirely, so CI does not check their safe
   failure (`unknown`, never a wrong answer). Not changed; `verify_all`
   checks it locally (2 `unknown`, 0 different).
7. The sampler: correct and unbiased; the CI mix check now has a margin
   (194 formulas with lambdas, 150 needed).
8. Simplified as suggested: no `.z3` mount or `SEAHORN` in the test step
   (static libz3; opsem's `lit.cfg` uses `which('sea')`), no second `pip
   install filecheck`, one `seahorn --version`, one test step for both
   suites, no restore key from the other job's cache; `meson` pinned by
   hash.

## Result on seahorn/seahorn#618

[OBS 2026-11-24] The fixed commit (`ed40fa9f`) passed on the fork, then
went to the PR branch as a fast-forward (`2f78f904..ed40fa9f`: the merge,
the generator fix, the CI commit). #618's own run 45508026660:
- `bitwuzla` **passes** (27 min; Z3 and Bitwuzla built from scratch there):
  "Bitwuzla version 0.9.1"; `units_bitwuzla` 49/49; opsem 127 + 1 expected
  failure, 2 left out, 238 of 238 solving commands with `smt-bw`; opsem2
  50/50, 55 of 55;
- `test`, `lint` (commitlint), `clang-format` pass; `licensing` fails (SPDX
  headers, the user's decision).

| Criterion | Result |
|---|---|
| C1 | met: Bitwuzla required, version and libraries checked in the log |
| C2 | met with Z3 5.1.0 (49/49). With Z3 4.8.9 and 4.14.1 it was not: reported in steps 2-3, not hidden |
| C3 | met |
| C4 | met: the planted bug turned the job red |
| C5 | met: the `test` job unchanged and passing; the script's default path unchanged (reviewed) |
| C6 | met: units 49/49, opsem 127 + 1 + 2 `unknown`, opsem2 50/50 after the merge; the two failing local rows were my tools (fixed) |
| C7 | done: 8 findings, 2 real defects fixed, 1 (the PPA) left to the user |

**Not checked by CI:** calloc.01/02's safe failure (left out; `verify_all`
checks it locally); the other suites, random programs, sanitizers,
mutation and coverage (local `verify_all` only); macOS.

## Step 6: the full local run after the generator fix

[OBS 2026-11-24] `verify_all.sh --clam --coverage --mutation --sanitizers`
on `ed40fa9f` (`~/builds/seahorn/results/verify-2026-11-24-1813-ed40fa9f/`):
every row PASS except **mutation: FAIL, 241/255 caught, 1 unexplained
survivor**. On 2026-11-19 (`4ebc4f98`) it was 242/255, 0 unexplained. The
one change is `interface: assumed narrow guard not cleared`
(`check_with_assumptions()` keeps the previous assumption check's
narrow-array flag), KILLED then and SURVIVED now.

[OBS 2026-11-24] Why: only `random scopes, assumptions and cores agree with
z3` ever caught it. The generator fix (`uniformBelow`) changed which scripts
seed 1 draws, and the new ones never run two assumption checks in a row
with a narrow array equality in the first. The fixed test `scopes restore
the model guards` asks for values with a plain `check()` after the
assumption check, and `check()` clears the flag anyway. So the catch was
luck. The bug itself fails safe (the next model has no values, answers stay
right), but it is a real bug, and a test should catch it every time.

**Pass criteria (written before the change):**
- M1: a fixed check in `scopes restore the model guards` (an assumption
  check with the guard, then one without, then the model) fails with the
  mutant and passes without it: `mutate_bitwuzla.py build 'assumed narrow
  guard'` says KILLED, by that test case.
- M2: `units_bitwuzla` 49/49 on the real code.
- M3: a new `verify_all.sh --mutation` run: mutation row PASS, 0
  unexplained survivors, and every other row PASS.

[OBS 2026-11-24] The change (`units/units_bitwuzla.cpp`, `scopes restore
the model guards`; not committed yet): for each guard (quantifier, narrow
array equality), an assumption check with it, then one with `y = 3` only;
that model must give `x = 5` and `y = 3`. clang-format: no changes.
- M1 **met**: `mutate_bitwuzla.py build 'assumed narrow guard'` →
  `KILLED ... bitwuzla.scopes restore the model guards`. The test case
  alone passes on the real code (44/44 assertions).
- M2 **met**: `units_bitwuzla` 49/49, 12627 assertions (8 more than before).
- M3 **met**: `verify_all.sh --clam --coverage --mutation --sanitizers`
  (`~/builds/seahorn/results/verify-2026-11-24-2019-ed40fa9f+1-changed-files/`):
  **VERIFY ALL: PASS**. Mutation 242/255, 0 unexplained survivors (the 13
  known equivalent ones); the mutant is now `KILLED ... bitwuzla.scopes
  restore the model guards`. Every other row PASS with the same numbers as
  the 18:13 run, except one line on the Z3 side of `random`: smt-z3
  "harness reached" 165, was 166. In `results.tsv`, Z3 timed out on p0046
  this time (sat before) and answered p0074 (timed out before); its UNKNOWN
  count stays 21. Load-dependent Z3 time limits, not our code (p0046 is the
  slow program parked on 2026-11-19).

[OBS 2026-11-24] Lesson: a random test that catches a planted bug catches
it for that seed only. Once a planted bug is caught only by a random test,
a fixed test should be added for it. To check: which other mutants are
KILLED only by `random ...` test cases (parked).
