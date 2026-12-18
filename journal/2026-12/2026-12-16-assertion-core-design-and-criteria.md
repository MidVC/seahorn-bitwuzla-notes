# Assertion cores · original design and criteria C1–C12

[OBS 2026-12-18] Historical evidence for step 3.3. See `2026-12-16-step-3.3-assertion-cores.md`
for the final implementation and `2026-12-18-phase-3-verification.md`
for the combined results. Earlier plans and worktree results below
refer to their original revisions.

SeaHorn branch `bitwuzla-support` @ `95567415` (plan 3.2; Bitwuzla 0.9.1,
Z3 5.1.0, LLVM 18). Goal (plan): give SeaHorn the *assertions* behind an
`unsat` answer, from Bitwuzla's `PRODUCE_UNSAT_CORES` and
`get_unsat_core()`. The plan's acceptance: each core is unsat on its own
(Z3 checks); answers are unchanged with cores on. Uses of the cores ("why
is it safe", dead `assume`s, VC slicing) are measured later (4.2).

## What is there today

- [FACT] **Only the direct Z3 engine gives cores of assertions.** With
  `--log=bmc_core`, after `unsat`, `BmcPass::runBmcEngine` prints
  `CORE BEGIN`, one side constraint per line, `CORE END`
  (`lib/seahorn/BmcPass.cc:438-449`, branch bitwuzla-support; 411-422 on `dev18`). `BmcEngine::unsatCore`
  (`lib/seahorn/Bmc.cc:114-117, 152-202`) resets the solver, asserts each
  side constraint `v` as `a => v` with a fresh literal `a`, checks under
  all the literals, and then shrinks the core: re-checks under the core
  until it stops shrinking, then drops one literal at a time (a minimal
  core, at the cost of one check per constraint).
- [FACT] **The generic engine has none.** `SolverBmcEngine`
  (`lib/seahorn/SolverBmc.cc`, used by `smt-z3` and `smt-bw`) has no
  `unsatCore`, and `runSolverBmcEngine` has no `bmc_core` log. It adds each
  side constraint with its own `add()` (`SolverBmc.cc:108-111`, branch bitwuzla-support), so a core
  can name single constraints.
- [OBS 2026-12-16] On `scratch/mwe/inc_safe.c` with `--log=bmc_core`: `z3`
  prints a core of 2 constraints (`x < 100` and `x = 0xffffffff`);
  `smt-z3` and `smt-bw` answer `unsat` and print no core.
- [FACT] **The interface has assumption cores only.** `Solver::unsat_core`
  (`include/seahorn/Expr/Smt/Solver.hh`) gives the assumptions of the last
  `check_with_assumptions` behind `unsat`. The Bitwuzla adapter gives
  nothing after a plain `check()` (its header says so).
- [FACT] **Bitwuzla.** `get_unsat_core()` gives the assertions behind the
  last `unsat`; it needs `PRODUCE_UNSAT_CORES`
  (`include/bitwuzla/cpp/bitwuzla.h:1682-1695`,
  `src/api/cpp/bitwuzla.cpp:1570-1583`). The adapter already turns on
  `PRODUCE_UNSAT_ASSUMPTIONS` at the first check with assumptions, and that
  option turns on `PRODUCE_UNSAT_CORES` too (`src/option/option.cpp:829-834`):
  a new instance gets the assertions again, in their scopes
  (`enableCores()`, plan 1.8). The option changes preprocessing, and in 1.8
  it made a `sat` check `unknown`, so it is off until asked for.
- [FACT] **Bitwuzla maps its core back to the original assertions, but
  does not check it in a release build.** `SolvingContext::get_unsat_core`
  (`src/solving_context.cpp:147-166`) starts from the constant `false` when
  preprocessing found the assertions inconsistent, then traces back through
  `Preprocessor::post_process_unsat_core`
  (`src/preprocess/preprocessor.cpp:161-210`). The check that every core
  element is an original assertion is under `#ifndef NDEBUG`. So the
  adapter checks that every term of the core is one of its assertions.

## Design

- **Interface: `Solver::enable_assertion_cores()`**, a new virtual method
  with a default that returns false (Z3 and Yices adapters: nothing
  changes). Contract: it turns on cores of assertions until `reset()`;
  after a later `check()` that answers UNSAT, `unsat_core()` gives
  assertions that are unsat together. Like `add()`, it ends the life of
  models and cores.
- **Bitwuzla adapter.** `enable_assertion_cores()` calls `enableCores()`
  (the 1.8 path: a new instance with unsat assumptions, so with cores, and
  the assertions again in their scopes) and remembers the request.
  `reset()` forgets it. After an UNSAT `check()` with the request on,
  `unsat_core()` asks `get_unsat_core()` and gives the asserted Exprs whose
  terms are in it, each term once, in the order asserted. If Bitwuzla names
  a term that is not an assertion, gives an empty core, or throws, the
  core is every assertion (still a core, since the check was unsat) and an
  error is logged. After `check_with_assumptions`, `unsat_core()` gives the
  assumption core, as before.
- **Engine: `SolverBmcEngine::unsatCore(ExprVector &out)`**, after
  `solve()` answered UNSAT: turns on cores of assertions, checks again, and
  on UNSAT gives the solver's core. It returns why there is no core
  otherwise: the last answer was not unsat, the solver gives no cores of
  assertions, or the check with cores on answered something else. The
  answer of `solve()` stays. **Checking again** (instead of turning cores on
  before the first check) keeps the printed answer the one without cores,
  by construction, as the Z3 engine does; it costs a second check, only
  when cores are asked for.
- **SeaHorn: `--log=bmc_core` for `smt-*`**, printed as the Z3 engine
  prints it (`CORE BEGIN`, one constraint per line [SUPERSEDED → 2026-12-16-assertion-core-review-and-lit.md: an n-ary operator prints over several lines], `CORE END`). With no
  core, a warning with the reason and no `CORE` lines: an empty block
  would read as "nothing is needed".
- **Testing hook: `--horn-bmc-check-core=FILE`** (hidden), with
  `--log=bmc_core`: Z3 (a fresh `z3_solver_impl`) checks each core alone
  and appends one line to FILE: `CORE-UNSAT k of n`, `CORE-SAT k of n` or
  `CORE-UNKNOWN k of n` (k constraints of the n side constraints), or
  `NO-CORE reason`. Like the formula check, it turns the plan's acceptance
  into something every opsem RUN line can be judged on.
- **Safe failure:** no new path can change an answer (the second check's
  answer is used only to decide whether there is a core). A core is
  printed only after an UNSAT check with cores on; Bitwuzla's core is
  replaced by every assertion if it names something else; anything else
  gives no core.
- **Not minimal.** Bitwuzla's core is whatever it found, not minimal. The
  Z3 engine's is minimal. The lit note compares the sizes; shrinking (with
  `check_with_assumptions`, as `Bmc.cc` does) is left for 4.2 if a use
  needs it. The plan's "compare with `--horn-bmc-muc`": that option is
  Path BMC's (`PathBmc.cc:159-172`), which is not planned (2.4), so the
  comparison is with the Z3 engine's `--log=bmc_core`.

## Pass criteria (written before the code)

- **C1, unit tests** (`units_bitwuzla`):
  - without `enable_assertion_cores()`: after an UNSAT `check()`,
    `unsat_core()` gives nothing and logs no error (as before);
  - `enable_assertion_cores()` returns true for Bitwuzla, false for
    `z3_solver_impl`;
  - after it, an UNSAT `check()` gives a core that is non-empty, a
    subsequence of the assertions (each once, in order), and unsat for Z3;
    on `x = 1, y = 2, x = 2` it leaves `y = 2` out; an Expr asserted twice
    appears once;
  - turned on with scopes open: the scopes stay (pop restores the
    assertions, answers right), and the core has only assertions of open
    scopes;
  - it ends a model (a model of the check before gives no values);
  - `reset()` turns it off; with assumptions, `unsat_core()` gives the
    assumption core as before; after `sat`, `unknown` (a time limit) or an
    assertion not encoded, no core;
  - the fallback (every assertion) is reached by a test, or listed in C9
    with a reason.
- **C2, fuzzers.** The script fuzzer turns cores of assertions on at a
  random step in half of the scripts. Default run (`FUZZ_N`) and each
  engine configuration: 0 disagreements with Z3; no unexplained unknown
  (complete configurations); every core of assertions non-empty, a
  subsequence of the open assertions, and unsat for Z3: 0 bad; without the
  request, every core after an UNSAT plain check empty: 0 not. Default run:
  at least one core of assertions, and at least a tenth of them smaller
  than the assertions. Complete configurations: at least one.
- **C3, SeaHorn hand runs** (a new `scratch/mwe/cores.c`, safe, with an
  `assume` it does not need):
  - `smt-bw --log=bmc_core`: `unsat`, one `CORE` block, `CORE-UNSAT` in the
    check file, the core smaller than the side;
  - `smt-z3 --log=bmc_core`: `unsat`, no `CORE` block, the warning, a
    `NO-CORE` line;
  - `z3 --log=bmc_core`: the `CORE` block as before;
  - a `sat` program with `--log=bmc_core`: no `CORE` block, nothing in the
    check file;
  - without `--log=bmc_core`: no core is computed (no second check: nothing
    in the check file).
- **C4, safe failure:** a check with cores on that is not unsat gives no
  `CORE` block, a `NO-CORE` line with the reason, and the first check's
  answer. Shown on a SeaHorn input where it happens, if one is found;
  otherwise said so here and covered by C1 and C8.
- **C5, answers unchanged:** opsem and opsem2 with `smt-bw` and
  `--log=bmc_core --horn-bmc-check-core`, every RUN line rerun: every
  answer equals the default `smt-bw` run's, 0 different.
- **C6, every core checked:** on those runs, every RUN line that answers
  `unsat` has a `CORE-UNSAT` or a `NO-CORE` line; 0 `CORE-SAT`; each
  `CORE-UNKNOWN` and `NO-CORE` counted and explained. Reported, not judged:
  core sizes against the side and against the Z3 engine's minimal cores on
  the same lines, and the time of the second check.
- **C7, the default unchanged:** without `--log=bmc_core`, every other
  `verify_all` row gives the `smt-bw` numbers of the last run (`95567415`).
- **C8, planted bugs** by a separate agent that has not seen the tests
  (adapter, engine, `BmcPass`; `MUTATE_MODE=cores`): score, and every
  survivor explained.
- **C9, coverage:** every new line run, or listed with a reason.
- **C10, review:** a fresh agent, on the code and this design.
- **C11:** `verify_all.sh --clam --coverage --mutation --sanitizers`: every
  row PASS, with a new `cores` row for C3 to C6, and C2 in the `units` row.
- **C12, an example:** `scratch/mwe/cores.c`; `run_mwe.sh` answers it
  `unsat` with both solvers.

Not in this step: shrinking cores; cores in the Z3 adapter (the default
false); the uses of cores (4.2); `print_unsat_core`; the vacuity solver's
checks.
