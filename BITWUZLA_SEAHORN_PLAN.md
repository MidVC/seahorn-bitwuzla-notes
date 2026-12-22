# Plan: Bitwuzla as a SeaHorn backend

The author's working plan, published 2026-12-21. Started 2026-10-14 against SeaHorn `dev18` @ `839a3d57`
and Bitwuzla 0.9.1.
- **Compacted 2026-11-26.** Finished steps are summarized, and their
  details are in each step's journal (`research-notes/journal/`). The full
  text before compaction is in `scratch/BITWUZLA_SEAHORN_PLAN.before-2026-11-26.md`.
- **Step numbers are unchanged,** because the notes cite them.
- **Line numbers** in `[code]` citations predate the 2026-11-24 merge of
  `dev18`, unless noted.

**Tags:**
- **[code]**: checked against the SeaHorn source.
- **[docs]**: from Bitwuzla's 0.9.1 docs, not yet run.
- **[proposal]**: a design choice.

**Marks:** ✅ on a header means the step is done and its acceptance passed;
`[x]` marks one item.

---

## Overview

| Phase | Outcome | Status / effort |
|---|---|---|
| 0 | Bitwuzla builds and links; Z3 baselines recorded | ✅ 2026-10-14 |
| 1 | Mono BMC (`--horn-bmc-solver=smt-bw`) gives correct answers, models, cores and traces, in default and lambda memory mode | ✅ 2026-11-19 (planned 2–4 weeks, took 5) |
| 2 | The rest of what SeaHorn asks a solver: struct memory models, a time limit, the vacuity solver; Phase 1's known gaps | 3–5 weeks |
| 3 | Additional Bitwuzla features | 3.1–3.6 and 3.8 implemented locally. 3.7 deferred |
| 4 | Evaluation of Phases 1–3 and a write-up; CI and upstreaming (started 2026-11-24) | 1–2 weeks, plus the studies |

**Order:**
- Phases 2 and 3 can run in parallel.
- **Evaluation (4.1, 4.2) comes after the Phase 3 features are in** (the
  user's choice, 2026-11-26). Phase 3 steps check correctness only, and one
  benchmark campaign then measures everything.
- CI and upstreaming (4.3, 4.4) run alongside.
- Path BMC (2.4) is not planned; it is at the end of the file.

**Every step:**
- follows the verification rules in `URA/CLAUDE.md`: criteria first, Z3
  differential testing, planted bugs by a separate agent, safe failure, a
  fresh review, a correctness case, and `scratch/verify_all.sh`;
- adds an example to `scratch/mwe/` that needs the step;
- never lowers the opsem/opsem2 pass count;
- is one commit.

## Bitwuzla 0.9.1 facts that shape the remaining work

From Phase 1; the details are in the step journals.
- **Options are fixed when the instance is built**
  (`BitwuzlaSolverImpl.cc:160-169`). Turning `PRODUCE_UNSAT_ASSUMPTIONS`
  on at construction made a 1.6 formula `unknown`, so the first assumption
  check turns it on instead (1.8).
- **Errors are C++ exceptions.** Files that call Bitwuzla build with
  `-fexceptions`, and every `Solver` method catches.
- **A model is valid only until the solver changes** (the generation
  counter, 1.5). Z3's models survive changes.
- **Narrow array equalities can get wrong model values.** While an equality
  between arrays with indices narrower than 32 bits is asserted, the model
  gives no values (1.6).
- **Equalities between constant arrays** answer `unknown` (calloc.01/02).
  They can also leave later checks in the same instance `unknown` (parked).
- **Quantifiers:** with a quantifier asserted, the model gives no values.
  The quantifier procedure ignores both time-limit mechanisms: a check ran
  3 h past a 5 s limit (1.7).
- **`ite` between lambdas aborts `check_sat`.** The encoder moves the `ite`
  inside a lambda (1.7).
- **`print_formula` can't be relied on.** It prints the preprocessed
  formula, and its `lambda` output can't be read back. So `to_smt_lib`
  prints the adapter's own record of the assertions (1.8).
- **Z3 is not a perfect oracle.**
  - 5.1.0 answered `sat` wrongly on some lambda equalities.
  - 4.8.9, in SeaHorn's CI image, gets `bvsmul_no_overflow` wrong at
    widths 1–4.

  So a Z3 `sat` never proves a difference unless Z3's values also show one.

---

## Phase 0: Environment and baselines ✅

- **0.1 ✅ Bitwuzla 0.9.1**, built at commit `8d1eb010` with Homebrew Clang
  18.1.8 and installed shared at `$HOME/opt/bitwuzla-0.9.1`.
  - CaDiCaL 2.1.2 is the only SAT backend; Kissat and CryptoMiniSat need a
    rebuild, for 3.1.
  - `scratch/bw_hello.cpp` checks the install.
  - Journal: `2026-10-14-bitwuzla-build-and-link.md`.
- **0.2 ✅ Baselines** with `scratch/run_baseline_0.2.sh [cfg ...]`. It
  refuses a run in which the flag didn't reach the executed commands.
  - Found: CI's `-D opsem-opts` (hyphen) did nothing, and opsem2 ignored
    `opsem_opts` (both fixed upstream in #601).
  - Found: zsh drops an unquoted `-D` parameter.
  - Journal: `2026-10-14-lit-baselines.md`.
- **0.3 ✅ Build trees** live in `$SEAHORN_BUILDS` (default
  `~/builds/seahorn`):
  - `build/`: `WITH_CLAM=OFF`, with Bitwuzla;
  - `build-clam/`: Clam, no Bitwuzla;
  - `build-cov/`: coverage;
  - `build-ubsan/`: the UBSan build.

  Notes:
  - A new tree needs the main tree's `CMAKE_CXX_FLAGS` (`-nostdinc++
    -I…/llvm@18/include/c++/v1
    -D_LIBCPP_ENABLE_CXX17_REMOVED_UNARY_BINARY_FUNCTION`).
  - Yices is not installed: Homebrew's 2.7.0 doesn't compile with SeaHorn's
    adapter, and upstream CI pins 2.6.1.
  - `units_z3`'s `expr.neg` fails with Z3 5.1.0 (a syntactic comparison).
  - Journal: `2026-10-14-build-configurations.md`.

---

## Phase 1: Smallest working example, then features ✅

**Rewritten 2026-10-29.** The first attempt wrote the whole encoder
(`0efbdadc`) and adapter (`22c723b5`) before anything ran. Both were
reverted (`654c3098`, `7db2c77b`), and Phase 1 restarted from the smallest
working example. The old plan is in
`scratch/BITWUZLA_SEAHORN_PLAN.before-2026-10-29.md`.

**Files:**
- `cmake/FindBitwuzla.cmake`;
- in `lib/seahorn/Smt/`: `MarshalBitwuzla.cc`, `BitwuzlaSolverImpl.cc`,
  `BitwuzlaModelImpl.cc`, `BitwuzlaSmtLib.cc`, `EncodingCheck.cc`,
  `BitwuzlaEncodingCheck.cc`, with headers in `include/seahorn/Expr/Smt/`;
- `units/units_bitwuzla.cpp`.

**Commits:** on 2026-11-24, seven commits were rewritten to fix a commit
message for commitlint. The table gives the current hash, then the old one
in parentheses. Notes up to 2026-11-19 cite the old ones, which stay on the
fork's tag `bitwuzla-support-before-reword`.

| Step | Delivered | Key result | Commit | Journal (`research-notes/journal/`) |
|---|---|---|---|---|
| 1.1 Build integration ✅ | `WITH_BITWUZLA=AUTO\|ON\|OFF` (default `AUTO`); `BITWUZLA_HOME` pins a prefix and makes it required; header from the library's prefix; shared library only; a link test; `seahorn --version` prints the version | `scratch/test_find_bitwuzla_1.1.sh` 25/25 | `ce226670`, `fa82ad3e` | `2026-10-14-bitwuzla-build-integration.md`, `2026-10-22-bitwuzla-smart-detection.md` |
| 1.2 Selector ✅ | `SolverKind::BITWUZLA`, `--horn-bmc-solver=smt-bw`, Path BMC `bw` (refused) | selector script passes | `406c728e` | `2026-10-15-smt-bw-selector.md` |
| 1.3 Smallest working example ✅ | encoder for Bool and common BV operators; adapter `add`/`check`/`reset`; a failed `add` makes every later check `unknown` | opsem 48 + 1, opsem2 16; 0 wrong | `959ea729` | `2026-10-29-step-1.3-smallest-working-example.md` |
| 1.4 All BV operators ✅ | every `BvOpKind`; overflow predicates with Z3's one-direction meaning; `INT2BV`, `BV2INT`, `BEXT_ROTATE_*` rejected | every operator vs Z3 on all 3-bit inputs; opsem 86 + 1, opsem2 21 | `615ef6fd` | `2026-10-30-step-1.4-bit-vector-operators.md` |
| Recheck of 1.1–1.4 | truth tables; random formulas vs Z3; encoding errors become `UnsupportedExpr` | 320,000 checks, 0 disagreements; planted bugs 67/68 | `9548f65d` (`4639f539`) | `2026-11-08-verification-of-steps-1.1-1.4.md` |
| Verification tools | formula check (`--horn-bw-check-encoding=FILE`), coverage, `verify_all` | 2485 formulas `SAME`, 0 `DIFFERENT` | `c061f4b6` (`1ab43e7b`) | `2026-11-10-verification-tools.md` |
| 1.5 Models and traces ✅ | `bitwuzla_model_impl`, generation counter, value decoding | traces and harnesses reach the error; `test/cex` 1/5 | `1c110ca8` (`8b85c705`) | `2026-11-10-step-1.5-models-and-traces.md` |
| 1.6 Memory as arrays ✅ | BV→BV arrays, constant arrays, array values; structs evaluated field by field; two narrow-array guards | `test/cex` 5/5; 170 RUN lines same as `smt-z3` | `38b63935` (`29b09883`) | `2026-11-10-step-1.6-memory-as-arrays.md` |
| 1.7 Lambdas and binders ✅ | `lambda`, `forall`/`exists`, `fapp`, stores into functions, pointwise function equality, `ite` of functions | opsem 123 + 1, opsem2 50/50 | `70198da4` (`0a0d2691`) | `2026-11-12-step-1.7-lambdas-and-binders.md` |
| 1.8 Rest of the interface ✅ | push/pop, `check_with_assumptions`, `unsat_core`, `to_smt_lib` (own printer) | script fuzzer 108,945 checks, 0 disagreements; `-o` files read by both binaries | `2f78f904` (`4ebc4f98`) | `2026-11-18-step-1.8-rest-of-the-interface.md` |
| 1.9 Regression runs ✅ | every opsem/opsem2 RUN line vs `smt-z3`; mcfuzz, memssa, gsa, bmc (mono) | 0 different answers | on 1.8's commit | `2026-11-19-steps-1.9-1.10-regression-and-soundness.md` |
| 1.10 Differential and soundness checks ✅ | random C programs with native truth; Bitwuzla self-checks; UBSan | 4,500 programs, 0 wrong; 92,240 formulas `SAME`; 0 UBSan reports | on 1.8's commit | same |

**Exit criteria, met 2026-11-19:**
- the unit tests pass;
- every difference from `smt-z3` is accounted for;
- no unexplained disagreement;
- a journal records the versions;
- traces: met in a stronger form, which the user accepted. Where the block
  sequences differ (147 of 2496 programs), both counterexamples reach the
  error, except in the known lambda-mode case.

**Today** (`verify_all` 2026-11-24, after merging `dev18`):
- opsem: 127 pass + 1 expected failure, and 2 `unknown` (calloc);
- opsem2: 50/50;
- 300 RUN lines: 296 the same as Z3, 0 different;
- planted bugs: 242/255 caught (13 shown equivalent);
- line coverage: 96.66%.

---

## Phase 2: The rest of what SeaHorn asks a solver to do

### 2.1 Struct memory models (wide, fat, extra-wide, tracking) ✅
**Goal:** `--horn-bv2-widemem`, `--horn-bv2-extra-widemem`,
`--horn-bv2-fatmem` and `--horn-bv2-tracking-mem` work with `smt-bw`.

**The premise was wrong (2026-11-26).** The step was written to flatten
struct sorts in the encoder, because "Z3 and Yices have native tuples".
They don't: SeaHorn's Z3 encoder has no case for struct terms, and the
struct code cited (`MarshalYices.cc:628`, `Z3.hh:402`) is model
evaluation. Opsem keeps struct registers as `MK_STRUCT` values, and
extracting a field of one simplifies away, so on SeaHorn's test suites no
struct term reaches a solver. No encoder change is needed. (The review found
one input that does send one: vector element operations on pointers, a
SeaHorn bug; `smt-z3` crashes there and `smt-bw` answers `unknown`;
parked.)

**Done instead** (journal `2026-11-26-step-2.1-struct-memory-models.md`):
- measured under each option, every opsem/opsem2 RUN line: 0 different
  from `smt-z3`; the only `unknown`s are constant-array equalities;
- the formula check under each option: no assertion fails to encode;
- counterexamples under each option (`check_traces.py`, new `MEM_OPT`);
- a unit test that a struct term, should one arrive, is refused safely;
- a `verify_all` row, `memmodels`, with built-in negative controls, the
  tracking extra-wide manager (`--horn-bv2-extra-widemem
  --horn-bv2-tracking-mem`; tracking-mem alone leaves the default one), and
  the vector-ops reproducer `scratch/memmodels/vec2.ll`.

Status: done 2026-12-01. Full `verify_all` on `86a52d07` passes every row;
S4 not met as written (the known lambda-mode trace, not exempted); the
correctness case is in the journal entry.

### 2.2 A time limit for every solver ✅
**Goal:** mono BMC can bound each check. A check that runs out answers
`unknown`, never `unsat`.

**Built (2026-11-26/27; journal `2026-11-26-step-2.2-time-limit.md`):**
- `Solver::set_timeout(ms)` (0: none); returns false by default, so Yices
  keeps "cannot" (mono BMC then warns).
- Z3 adapter: Z3's `:timeout`, kept across `reset()`; at most 4294967294
  (4294967295 is Z3's "none").
- Bitwuzla adapter: a deadline `Terminator` on every instance. A check with
  a quantifier first runs in a forked child killed at the deadline (Bitwuzla
  0.9.1's quantifier procedure never looks at the terminator); the parent
  re-runs only a child's sat/unsat, for the model and core. The child
  resets signal handlers, ends by itself (`alarm`, Linux
  `PR_SET_PDEATHSIG`), and writes nothing but one byte.
- `--horn-bmc-solver-timeout=SEC` for mono BMC's generic route; warnings
  for the direct z3 engine and path BMC.

**Known limit:** a quantifier-free Bitwuzla check stops only where Bitwuzla
looks at its terminator (between preprocessing rounds, at the start of
bit-vector solving, in CaDiCaL): one long pass can overrun it (review: 19.6 s
past 200 ms, answer still `unknown`). A hard bound for every check costs
about twice the time of every check that finishes; parked, the user's call.
Bitwuzla 0.10/0.11 pass the terminator to the quantifier procedure's MBQI
sub-solver; whether a newer version also fixes the overruns is unchecked.

**Found 2026-12-01 (Z3, not ours):** after a check cancelled by
`:timeout` on Z3's non-incremental path, the next `sat` model can be wrong
(Z3 5.1.0, reproduced without SeaHorn). It makes one unit test fail under
heavy load. Mono BMC never meets it. Test change and report: parked.

Status: done 2026-12-01. Full `verify_all` on `86a52d07` passes every row
(planted bugs: 42 of 47 caught, 5 explained; one first caught only by a
race is now caught by a test without timing); the correctness case is in
the journal entry.

### 2.3 The opsem vacuity/assertion solver ✅
**Goal:** `--horn-bv2-vacuity-check` and `--horn-bv2-vacuity-check-inc` can
use Bitwuzla.
- [code] `Bv2OpSemContext` makes its own `ZSolver<EZ3>` with logic
  `QF_ABV` (`BvOpSem2.cc:2855`, current). That is exactly Bitwuzla's core
  logic.
- [proposal] Hold a generic `solver::Solver` instead, chosen by a new
  option (e.g. `--horn-bv2-vacuity-solver={z3,bw}`).
- ~~The incremental mode needs push/pop or assumptions.~~ **Wrong
  (2026-11-27):** with `-inc` the assertion check only skips the reset and
  adds the negated consequent; nothing is ever taken back. The generic
  interface's `reset`, `add`, `check` and `to_smt_lib` cover it.

**Acceptance:** the vacuity tests (grep `vacuity` in `test/`) give the same
verdicts. Their speed (many small incremental queries) is measured in 4.2.

**Found (2026-11-27):** today's Z3 vacuity check gives up in lambda mode:
its `QF_ABV` logic refuses lambdas, so it answers `unknown` where Z3 with no
logic, and Bitwuzla, decide.

**Built (2026-12-01; journal `2026-11-27-step-2.3-vacuity-solver.md`;
commit `d620c4ba`, local):** `--horn-bv2-vacuity-solver=z3|smt-z3|smt-bw`
(default `z3`, unchanged). Evidence so far:
- default unchanged on opsem2 against the binary before (0 different);
- opsem2: the same report lines with all three solvers, both modes;
- 300 random programs against native truth: Bitwuzla 0 wrong and 0
  unknown (Z3: 30 unknown);
- formula check 0 different; hand inputs as expected; planted bugs 19 of
  22 caught, 3 explained; every changed line covered.

Not met as written: U3 (no opsem test calls a checked assertion, so 0
report lines) and U4 (four programs where `-O3` split the assertion; judged
per program by a rule written after the run).

Status: done 2026-12-01. Final `verify_all` on `d620c4ba`: **VERIFY ALL:
PASS**, planted bugs 301 of 324 caught (the 5 vacuity survivors
explained), 0 unexplained; correctness case in the journal.

### 2.5 Front end and user-facing flags
1. [x] `sea bpf`/`sea fpf` pass `--horn-bmc-solver=smt-bw` through to
   `seahorn` (checked 2026-11-24):
   - every opsem/opsem2 RUN line is `%sea` with `opsem_opts`;
   - #618's CI found the flag on 238 of 238 solving commands, and a planted
     encoder bug turned the job red;
   - locally, the formula check ran in 295 of 295 `seahorn` processes.

   Not checked: `sea yama`.
2. Document the flag in the README, or add a `--bmc-solver` alias.

### 2.6 Things that stay on Z3
Write these down, so nobody reports "SeaHorn without Z3":
- Horn solving / Spacer (`HornSolver.cc`). Bitwuzla has no CHC engine.
- Direct `ZSolver` users:
  - the `z3` BMC engine;
  - `HornCex`, `Houdini`, `PredicateAbstraction` and `MemSimulator`;
  - `--horn-large-reduce` (`VCGen.cc`).
- `INT_TY`/`REAL_TY` encodings (`ClpOpSem`, `UfoOpSem`).
- `--horn-bmc-engine=sea-mlir` (upstream, merged 2026-11-24). It runs
  `sea-vc` on an MLIR export, not a SeaHorn `Solver`.
- Path BMC: Z3 or Yices; `bw` is refused (end of file).

### 2.7 Phase 1's known gaps (added 2026-11-26)
These come from the Phase 1 reviews and #618's known limitations. Each is
parked in `research-notes/loose-ends/parked.md` with steps to resume.
Ordered by value:
1. **Counterexample values in lambda mode.**
   - While a quantifier is asserted, the model gives no values. So
     `memphi_lambda.c`'s trace shows `nondet()`, and 122 of the harnesses
     in 1.10 were this case.
   - Parked: "Models of lambda-mode programs whose memory meets at a PHI"
     and "Decode lambda values in models" (~half-day each).
2. **Constant-array equalities answer `unknown`** (calloc.01/02, default
   mode).
   - Options: rewrite such equalities before Bitwuzla sees them, or a newer
     Bitwuzla.
   - Related: an `unknown` that carries over to later checks (parked,
     ~half-day).
3. **Fixed tests for the four planted bugs that only random tests catch**
   (parked, ~1 h plus a `verify_all`).
   - A random test's catch holds for one seed only. The generator fix of
     2026-11-24 let a fifth such bug survive. A fixed test now catches it
     (2026-11-26, not pushed).
   - Do this before #618 leaves draft.
4. **The formula check is quadratic on terms with binders.** It only
   affects a testing option (parked, ~1–2 h).

---

## Phase 3: Additional Bitwuzla features

- The professor's decision on floating point and upstream scope is still pending.
- They are ordered roughly cheapest and most likely to pay off first.
- A step here adds the feature and checks that it is correct. Its effect is
  measured in 4.2.
- Option names are from the 0.9.1 docs.

### 3.1 Engine options ✅
[proposal] Add a pass-through flag, e.g. `--horn-bmc-bw-opt=name=value`
(repeatable). It is applied with `Options::set(long_name, value)` before
the instance is built.

The options worth exposing, with hypotheses to test in 4.2:

| Option | Values | Hypothesis |
|---|---|---|
| `SAT_SOLVER` | cadical (default), kissat, cms | Kissat faster on large one-shot BMC queries |
| `BV_SOLVER` | bitblast (default), prop, preprop | see 3.2 |
| `ABSTRACTION`, `ABSTRACTION_BV_*` | on for mul/udiv/urem ≥ 33 bits | helps 64-bit pointer arithmetic |
| `REWRITE_LEVEL` | 0–2 | overlap with SeaHorn's own simplifier |
| `PREPROCESS`, `PP_*` | various | vs SeaHorn's `--horn-bv2-simplify` |
| `NTHREADS` | ≥ 1 | scaling |
| `SEED` | | variance: run several seeds before claiming a difference |

Constraints:
- Leave `PRODUCE_UNSAT_ASSUMPTIONS` to the adapter (see the facts above).
- The time limit belongs to 2.2.
- Kissat and CryptoMiniSat need a Bitwuzla rebuild (0.1).

**Acceptance:**
- the options reach Bitwuzla (log the final set);
- an unknown option name is an error, not ignored;
- under a few non-default configurations, opsem/opsem2 answers and the
  fuzzer still agree with Z3.

**Built 2026-12-01** in `8e83574b`. The repeatable
`--horn-bw-opt=NAME=VALUE` applies to every Bitwuzla instance, including
the vacuity solver and rebuilds after `reset()` or the first assumption
check. The adapter validates long names and ranges, reserves its own
and file-writing options, requires CaDiCaL and limits `memory-limit` to
values below 2^44. Interpolation tuning is available since 3.4.
`--log=bw.opts` prints the final settings. The following results are from
`2026-12/2026-12-01-step-3.1-engine-options.md`.
- opsem/opsem2 under four configurations: 0 answers different from
  `smt-z3`, lit results unchanged; each configuration's settings logged by
  every Bitwuzla solver;
- both fuzzers under six configurations: 0 disagreements, 0 bad models or
  cores;
- 55 settings refused or accepted as required; planted bugs 37 of 37 caught
  (after two test gaps they found were closed); fresh review: nothing
  serious; early review found a wrong-`unsat` path after a check that
  throws (fixed) and a latent crash with other SAT solvers (fixed).

Found: the `--horn-bmc-bw-opt` name became `--horn-bw-opt` (not BMC only).
Any unknown `--h...` option (so any mistyped `--horn-...`) prints the help
and exits 0: LLVM's `-h` alias (OPEN_PROBLEMS B4). Kissat needs a rebuild
*and* a time limit without a terminator.

Not met as written: E2 in build-clam (help and exit 0, not exit 1).

Status: done 2026-12-01. Final `verify_all` on `8e83574b`: **VERIFY ALL:
PASS**, planted bugs 338 of 361 caught (options 37 of 37), 0 unexplained;
every `smt-bw` number of the other rows unchanged; correctness case in the
journal.

### 3.2 Local search for fast bug finding ✅
- `prop`/`preprop` find `sat` witnesses fast but can't prove `unsat`, so
  otherwise they answer `unknown` [docs]. In BMC, a `sat` witness is a
  counterexample.
- [proposal] Either `--horn-bmc-solver=smt-bw-prop`, or 3.1's flag.
- [proposal] Portfolio: prop with a short budget (time or
  `PROP_NUPDATES`), then bitblast on `unknown`. Or run both in parallel and
  take the first definite answer.
- Local search is weak on arrays.

**Acceptance:**
- prop's `unknown` is never reported as safe (a test checks this);
- answers on opsem/opsem2 equal Z3's;
- every `sat` model passes Z3's check.

**Built (2026-12-01; journal `2026-12/2026-12-01-step-3.2-local-search.md`;
commit `95567415`, local):** no new solver name: 3.1's flag chooses
`bv-solver=prop` (bug finding only) or `preprop`, which *is* the
sequential portfolio (Bitwuzla runs local search with a budget, then
bit-blasting). New: local search alone gets preprop's budget for each of
`prop-nprops`/`prop-nupdates` not set, so a check it cannot decide is
`unknown` instead of never ending (3.1's R2); a time limit does not lift
it (both 0 for unlimited). Evidence so far:
- opsem/opsem2 under `prop`: 0 answers different from `smt-z3`; 122 of 126
  bugs found; safe lines `unsat` (preprocessing) or `unknown`. Under
  preprop's fallback: equal to the default line by line;
- hand runs: `unknown` never reported safe (mono BMC, vacuity lines, no
  harness); 300 random programs under `prop`: 0 wrong, 110 of 166 bugs
  found, every harness reaches the error; fuzzers under two new
  configurations: 0 disagreements;
- planted bugs 20 of 20 (after three test gaps were closed); two reviews:
  one risk in the C++ rule (one limit 0 left none; fixed), then none; the
  scripts' gaps fixed.

Found: preprop's budget is too small for some bugs local search finds
fast with no limit (a 32-bit factoring in 0.3 s); the parallel portfolio
is not built (nothing yet shows local search winning; 4.2 measures first;
the user's call).

Not met as written: L5 (4.99 s of solving CPU time against 5.0 s; the
check now uses 4.8 s, as the timeout row).

Status: done 2026-12-02. Final `verify_all` on `95567415`: **VERIFY ALL:
PASS**, with the new `localsearch` row; planted bugs 358 of 381 caught
(local search 20 of 20), 0 unexplained; every new line runs; every `smt-bw`
number of the other rows unchanged (the new example adds a row);
correctness case in the journal. L5 is the one criterion not met as
written (above).

For 3.3–3.6 and 3.8, ✅ means the revised local verification passed
on December 18. See the [results and limits](journal/2026-12/2026-12-18-phase-3-verification.md).
The original combined mutation run was replaced with independent
bound checks. Step 3.7 remains deferred.

### 3.3 Unsat cores of assertions ✅

Implemented on `bitwuzla-support` in `bd5d3732`. Use
`--horn-bmc-solver=smt-bw --log=bmc_core` and optionally
`--horn-bmc-core-timeout` and `--horn-bmc-check-core=FILE`. This is
separate from assumption cores (1.8). A second check enables cores and a
fresh solver confirms the returned subset. The original answer is preserved.

**Acceptance.** All 171 lit cores were smaller than the original formula.
Z3 confirmed 170 within 60 s. Standalone Z3 confirmed the last core
(`muchang.gstr.ll#3`) in 88.3 s. No answer or exit changed. Of 170
comparable Z3 minimal cores, 147 had the same size and 23 were smaller
than Bitwuzla's. Shrinking and applications such as VC slicing remain
evaluation topics.
[Correctness case](journal/2026-12/2026-12-16-step-3.3-assertion-cores.md)

### 3.4 Craig interpolants (experimental in 0.9.1) ✅

Implemented in `c6f18fb5`. Request a sequence along the recorded
block boundaries with `--log=bmc_itp`. Use `--horn-bmc-itp-timeout` and
`--horn-bmc-check-itp=FILE` for limits and independent checking.
Six tuning settings are now accepted via `--horn-bw-opt`, including
`interpolants-algo=pudlak`. The adapter controls production and refuses
printing statistics to stdout.

Z3 confirmed 132/136 opsem and 35/35 opsem2 sequences. Three requests
needed unsupported lemmas with fresh variables and one contained a
quantifier the decoder refused. All original answers were preserved.
Invariant inference and interpolation-based model checking remain separate
projects.
[Correctness case](journal/2026-12/2026-12-16-step-3.4-interpolants.md)

### 3.5 CNF / AIGER export ✅

Implemented in `775a9356`. Use `--horn-bw-write-cnf=FILE`,
`--horn-bw-write-aiger=FILE` or `--horn-bw-check-bitblast=FILE`.
AIGER output requires Bitwuzla built with AIGER support. Z3 confirmed
all 197 pairs. Of 101 refusals, 99 were decided before bit-blasting
and two left undecided abstractions. Two commands produced no solver
answer. No solver verdict changed.
[Correctness case](journal/2026-12/2026-12-17-step-3.5-cnf-aiger.md)

### 3.6 Quantified bit-vectors ✅

Implemented in `1f921f24`. The survey found lambda-mode memory
equalities as the source of quantified BMC queries. Bitwuzla now supplies
values for eligible terms after quantified sat checks. Stale models,
quantified terms and narrow-index array equalities retain safeguards.
The child-process timeout from 2.2 remains in place.

Z3 checked finite expansions for 1,327 formula models and 1,476 script
models with zero rejections. One further formula exceeded the expansion
cap. All 22 counterexamples replayed, including lambda mode.
[Correctness case](journal/2026-12/2026-12-17-step-3.6-quantified-bv.md)

### 3.7 Floating point (large)

**Deferred by request.** [Survey only](journal/2026-12/2026-12-17-step-3.7-floating-point-survey.md). Implementation awaits a scope decision.

- [code] Missing today:
  - the BV opsem has empty `FAdd/FSub/FMul/FDiv` cases
    (`BvOpSem2.cc:403-410`);
  - `visitFPExtInst` hits `llvm_unreachable` (`BvOpSem2.cc:586`);
  - Expr has no FP operators.

  Bitwuzla has IEEE-754 through SymFPU [docs].
- Steps:
  1. FP sorts and operators in Expr (`ExprOpFp.hh`), with type checking.
  2. LLVM FP semantics in `BvOpSem2`: rounding, NaN, sign of zero,
     `fptosi` poison.
  3. A Bitwuzla encoding. Z3 has FP too, so differential testing works.
  4. Benchmarks: SV-COMP's floats categories.
- It is the largest and most research-relevant item; discuss it with the
  professor first.

### 3.8 Incremental BMC ✅

Implemented locally in `fb62b03e`. One loop, monolithic BV2 BMC,
positive bound K. The bound counts visits to the optimized loop head.

```sh
sea bpf-inc -m64 --bmc=opsem --horn-bmc-solver=smt-bw \
  --horn-bmc-inc-bound=8 --horn-bmc-inc-check="$TMPDIR/inc.check" \
  scratch/mwe/incbmc.c
```

Use `smt-z3` for the generic Z3 backend and
`--horn-bmc-inc-mode=assume` for assumptions. Push/pop is the default.
The solver keeps the prefix and isolates each candidate exit. A fresh
check confirms sat and supplies the model for the counterexample.
An unsat result applies through K visits unless a later visit is
proved unreachable. The final reachability check never tests an exit
past K. Unsupported shapes and conflicting solver answers yield unknown.

Both modes and backends matched all 1,072 bound checks against independent
enumeration. In 150 random loop programs Bitwuzla had zero unknowns and
Z3 had six. All 200 counterexamples replayed. No decided answers
conflicted with native execution or a restart. Speed comparisons on a
benchmark corpus remain in 4.2.
[Correctness case](journal/2026-12/2026-12-17-step-3.8-incremental-bmc.md)

**Verification scope for 3.3–3.8.** Steps 3.3–3.6 and 3.8 passed the
revised local checks on Dec 18 (26 PASS, one coverage INFO, zero FAIL).
The [combined report](journal/2026-12/2026-12-18-phase-3-verification.md)
records the revised verification procedure, including failures and reruns.
There was no combined source-mutation campaign. Earlier scores refer to
their respective revisions. The verified revision `fb62b03e` and its
clang-format follow-up `5665f07c` were pushed to
[SeaHorn PR #618](https://github.com/seahorn/seahorn/pull/618).

---

## Phase 4: Evaluation, CI, and upstreaming

- 4.1 and 4.2 come after the Phase 3 features are in.
- 4.3 and 4.4 started early (2026-11-24).

### 4.1 Benchmarks ✅
- **Correctness:** SeaHorn's `test/` suites, and random programs
  (`scratch/random_programs.py`; 4,500 were run in 1.9/1.10).
- **Performance:**
  - an SV-COMP subset (ReachSafety-BitVectors and -Arrays; later Floats);
  - `verify-c-common`-style harnesses, if we can get them;
  - p0046, the first known slow case.
- Fix the set, time limit, machine and seeds before running anything.
- SeaHorn's front end names constants differently from run to run on some
  programs (parked). Keep each run's `-o` files, and compare answers, not
  names.

**Built (2026-12-02 to 2026-12-07; journal
`2026-12/2026-12-02-step-4.1-benchmarks.md`; no SeaHorn change, measured
on `95567415`):** scripts `bench_manifest.py`, `bench_run.py`,
`bench_check.py`, `bench_controls.py` and a `bench` row in `verify_all`.
The set: SV-COMP 2026 BitVectors 49, Arrays 440, AWS (aws-c-common) 353,
and p0046 = 843 tasks, fixed by a manifest with hashes; mono BMC, bound
50, 120 s and 12 GB per run, one run at a time.
- Solved: `smt-bw` **684**, Z3 (`smt-z3` and `z3` alike) 659. AWS 315 vs
  288; Arrays 330 vs 331; BitVectors 39 each; p0046 0 vs 1. Over the 647
  tasks all three solved: 620 s vs 634 s of solving time.
- 0 tasks with both `sat` and `unsat` (3076 definite answers);
  formula check 2,036,247 SAME, 0 DIFFERENT; 262 of 262 `sat` models
  checked. The 43 `sat` answers on safe tasks are SeaHorn's model, each
  explained; none is Bitwuzla's alone.
- Planted bugs in the scripts: 24 of 24 (16 at first; 11 controls added).
- Found in SeaHorn: OPEN_PROBLEMS B5 to B13 (B9 serious: a dead
  `br i1 undef` drops most of the program).

Not met as written: B8 (4 runs solved once and not in the repeat: the
formula's change from run to run, and the memory guard on a task at the
guard); and B13's clause that the other rows' numbers stay as in 3.2's
run (4 rows differ in counts that depend on time limits; no `smt-bw`
answer differs). Both in OPEN_PROBLEMS G6.

Status: done 2026-12-07. Final `verify_all` on `95567415`: **VERIFY ALL:
PASS**, every row, the new `bench` row included (59 of 59 controls);
planted bugs 382 of 405 caught, 0 unexplained; coverage 95.74%, as in
3.2; correctness case in the journal.

### 4.2 Metrics and studies
**Metrics:**
- solved instances, sat and unsat separately;
- PAR-2 and a cactus plot;
- time to first counterexample;
- memory.

Report any correctness disagreement separately. Record every flag
(`--horn-bv2-*`, the memory model, `--horn-large-reduce`), because flags
change which solvers run.

**Studies** (moved here from Phase 3 on 2026-11-26). Write each hypothesis,
and how it will be judged, before running:
1. Bitwuzla (default) vs Z3, through the generic route (`smt-z3`) and
   through Z3's direct engine. Start with why p0046 is slow.
2. The configuration study (3.1): solve time and solved count per
   configuration. This is the first publishable-shape result.
3. Local search (3.2): time to first counterexample on buggy benchmarks,
   vs bitblast and Z3. Record how memory-heavy each benchmark is.
4. Incremental vs restart (3.8).
5. The vacuity checks (2.3).
6. Any other Phase 3 feature that was chosen.

### 4.3 CI
**Done:**
- Earlier upstream fixes: #601 (the `opsem_opts` key, and opsem2
  forwarding it) and #614 (the fork's image owner).
- **The `bitwuzla` job on #618** (2026-11-24; journal
  `2026-11-24-ci-runs-bitwuzla-tests.md`).
  - Where: `.github/workflows/test-seahorn-docker.yml`, plus
    `docker/build_seahorn.sh` with the new `BITWUZLA_VERSION`,
    `Z3_VERSION`, `Z3_ROOT` and `UNITS` settings.
  - It builds GMP 6.3.0, MPFR 4.2.1, Bitwuzla 0.9.1 and Z3 5.1.0, pinned
    and cached. Meson needs `-Dlibdir=lib`, or the system's older GMP and
    MPFR load.
  - It runs `units_bitwuzla`, then opsem/opsem2 with `smt-bw`. The two
    calloc tests are left out.
  - It checks:
    - `seahorn --version` reports Bitwuzla 0.9.1;
    - `ldd` shows Bitwuzla, GMP and MPFR loaded from the prefix;
    - every solving command carries the flag;
    - no test was skipped.
  - It passes in 27 min from scratch. A planted encoder bug turned it red.
    The `test` job is unchanged and passes.
  - **Why it builds its own Z3.** The image's 4.8.9 can't parse SMT-LIB's
    overflow predicates and gets `bvsmul_no_overflow` wrong. 4.14.1 gives
    up on some checks. 5.1.0 needs libstdc++ 13, which comes from
    `ppa:ubuntu-toolchain-r/test` (unpinned).

**Open:**
- Run this job on Ubuntu 24.04 instead of using the PPA (the user decides).
- **No `smt-z3` job for the generic route yet.** CI runs only the direct
  `z3` engine. To confirm the route, look for the flag in the commands, or
  for `--log=bmc`'s "bmc using Z3".
- **Only local:** calloc's safe failure, random programs, planted bugs,
  coverage, sanitizers, and macOS (`verify_all`).
- `FindBitwuzla`'s `lib/<multiarch>` search is untested, because the job
  installs to `lib`.

### 4.4 Upstreaming
**Done: draft seahorn/seahorn#618** (`MidVC:bitwuzla-support` → `dev18`,
2026-11-24).
- It carries the cmake detection, selectors, adapter, tests and the CI job.
- On top of 1.8's commit:
  - `09eee7f6`, a merge of `dev18`;
  - `341ec455`, which makes the fuzzers draw the same formulas on every
    platform;
  - `ed40fa9f`, the CI job;
  - `7ec7748f`, the fixed test for the assumption guard (2026-11-26);
  - `41e0e06c`, SPDX headers on the 14 new files (2026-11-26).
- Checks: all five pass (lint, clang-format, licensing, build/test,
  `bitwuzla`; run of 2026-11-26).

**Before it leaves draft:**
- 2.7's four fixed tests.
- The professor decides when to mark it ready.

**Later PRs,** each stating which tests it enables:
- the `set_timeout` interface and the Yices TODO (2.2);
- the vacuity solver (2.3);
- Phase 3 options.

**Bug reports** (the user decides):
- Bitwuzla 0.9.1:
  - wrong values for equalities of narrow-index arrays;
  - the quantifier procedure ignores the time limit;
  - `ite` between lambdas aborts;
  - `print_formula` output can't be read back;
  - an `unknown` carries over after a constant-array equality.
- SeaHorn:
  - `icmp ult i1` builds `bvult` over Bools, and Z3 crashes;
  - vector element operations on pointers, under a struct memory model,
    build `extract-value` of a bit-vector, and Z3 crashes (2.1's review);
  - Path BMC's MUC ends the search on `unknown`;
  - the front end names constants nondeterministically.

---

## Risks and open questions

| Risk | Mitigation |
|---|---|
| Bitwuzla is much slower on some programs (p0046) | 2.2's limit makes it `unknown`; studied in 4.2 |
| Quantified checks can hang (lambda mode) | 2.2's process-level limit |
| Z3 is a wrong oracle on some inputs | a Z3 `sat` needs Z3's values to show the difference; random programs use native truth; Z3 pinned to 5.1.0 |
| A random test catches a planted bug for one seed only | fixed tests for random-only catches (2.7) |
| Results on one memory model generalize badly | run the suites under every `--horn-bv2-*mem` option (2.1) |
| SeaHorn's front end is not deterministic on some suites | compare answers and keep the `-o` files (4.1) |
| CI's toolchain PPA floats | the job logs the versions; Ubuntu 24.04 (4.3) |
| A newer Bitwuzla changes behavior the adapter works around | stay on 0.9.1; rerun `verify_all` before any upgrade; the guards have unit tests |

---

## Not planned

### 2.4 Path BMC with Bitwuzla — not planned
**Decided 2026-11-24:** the professor said Path BMC never worked well
enough to keep bringing it up, and the user decided not to plan it.
- Path BMC uses only the generic `Solver`, which the adapter has fully
  implemented since 1.8. So the backend needs no work for it.
- `bw` still stops with "Path bmc does not support Bitwuzla yet".

**If someone picks it up:**
1. Build Clam with Bitwuzla: `build-clam` has none, so add
   `-DBITWUZLA_HOME` to `scratch/build_seahorn_clam.sh`.
2. Replace the `assertion_failed` in the `PathBmcEngine` constructor
   (`PathBmc.cc:1073-1074`).
3. Compare against the baseline in `scratch/baseline-0.3/build-clam/`, with
   `scratch/run_bmc_baseline_0.3.sh bw`.
4. Use 2.2's timeout for `--horn-bmc-path-timeout`.

**Acceptance:** `test/bmc`'s Path BMC runs pass with `bw`, and MUC
refinement takes no more iterations.

**Known problems in Path BMC's own code** (the first two are parked):
- **The search can end early.** When MUC's check answers `unknown`, it
  returns an empty core (`PathBmcMuc.cc:26-33`), and an empty core ends the
  search (`PathBmc.cc:1399-1403`). Fall back to the whole path formula.
- **`--horn-bmc-smt-outdir` loses the counterexample.** It takes the model,
  then resets the solver (`PathBmc.cc:965-969, 1134-1140`), so a Bitwuzla
  model gives `nondet`. Dump first, or copy the values.
- **A model kept too long.** Path BMC keeps a model across later checks
  (`m_model`, `PathBmc.cc:966,1360`), but a Bitwuzla model is valid only
  until the solver changes.
