# Quantified model values · design, criteria Q1–Q12 and review

[OBS 2026-12-17] Historical evidence for step 3.6. See `2026-12-17-step-3.6-quantified-bv.md`
for the final implementation and `2026-12-18-phase-3-verification.md`
for the combined results. Earlier plans and worktree results below
refer to their original revisions.

## Design

- **Change** (`BitwuzlaSolverImpl.cc`, `eval_in_model`): drop the blanket
  guard on `m_quantified` and `m_assumed_quantified`. Keep the guards that
  still have a reason:
  - a term that itself has a quantifier gives `nondet` (a registered
    `forall` would get its abstraction's value, which is not worth
    trusting);
  - an assertion or assumption with an equality between arrays with
    narrow indices still gives `nondet` for every term. That is a
    different Bitwuzla problem (1.7);
  - a value that does not decode gives `nondet`.

  The flags stay: the time limit's forked check (2.2) still uses them.
- **Fuzzer oracle that does not trust any quantifier procedure.** For a
  `sat` formula with a quantifier, read the value of every constant. Then
  expand every quantifier into a conjunction (`forall`) or a disjunction
  (`exists`) over all values of its bound variable. The generator's bound
  variables have 1 to 4 bits, so at most 16 copies per quantifier, applied
  inside out. Z3 must find that quantifier-free formula, with the values,
  true. The answer's correctness is already checked separately (Z3's
  answer, where it has one). An expansion over a size cap is counted, not
  checked.
- **End to end:** the random C programs and the trace check already run
  each `smt-bw` counterexample natively. Their known case for lambda mode
  goes away: a missing value becomes a problem.
- **Not changed:** the time limit (2.2 already bounds quantified checks
  with a forked child), and answers.

## Pass criteria (written before the code)

- **Q1, survey:** the survey in `2026-12-17-step-3.6-quantified-bv.md`. Every builder of a quantified formula
  that reaches `solver::Solver` is named, with code locations.
- **Q2, unit tests:** after a `sat` with a quantified assertion, and with a
  quantified assumption:
  - constants and quantifier-free terms get values, and Z3 accepts them
    (the expanded formula);
  - a term with a quantifier inside is still `nondet`;
  - with a narrow-array equality, still `nondet` for every term;
  - after a later check that is not `sat`, the old model gives no values
    (unchanged).
- **Q3, fuzzer (formulas and scripts):** with the default settings, every
  `sat` answer to a formula with a quantifier has a value for every
  constant, and the expanded formula with those values is true for Z3:
  0 rejected. The number checked is reported: at least 10 in each fuzzer,
  and at least 90% of the quantified `sat` models (the rest counted as
  over the cap).
- **Q4, traces:** `check_traces.py` on the examples: `memphi_lambda`'s
  `smt-bw` trace has values and its harness reaches the error natively.
  18/18 OK, 0 known limitations.
- **Q5, random C programs:** in `verify_all`'s random row, every `smt-bw`
  `sat` harness reaches the error. The "known case (lambda mode, no
  values)" is removed from the script and becomes a problem.
- **Q6, safe failure:** a value is only ever a decoded Bitwuzla value, from
  the model of the last `sat` check. Everything else is `nondet` (the
  guards above, tested in Q2). Answers are unchanged (Q7).
- **Q7, answers unchanged:** opsem and opsem2 with `smt-bw`: the same
  answers and exit codes as the run before, and the formula check reports
  0 `DIFFERENT`.
- **Q8, planted bugs** by a separate agent that has not seen the tests:
  score, every survivor explained.
- **Q9, coverage:** every changed line run, or listed with a reason.
- **Q10, review:** a fresh agent, on the code and this design.
- **Q11:** the full `verify_all`: every row PASS.
- **Q12, an example:** `scratch/mwe/quant_values.c` (lambda mode, memory
  joined at a PHI, `sat`): `run_mwe.sh` answers it with both solvers, and
  its `smt-bw` trace replays natively.

Not in this step:
- values for memories that are lambdas (a function has no value: the
  decoder reads arrays only, unchanged);
- a faster quantifier procedure (Bitwuzla 0.10+ also stops it at the
  deadline; the plan keeps 0.9.1);
- quantified formulas from sources other than lambda-mode memory (the
  survey found none).

## As built: checks so far

[OBS 2026-12-17] wt-3.6, build-wt6 (Bitwuzla 0.9.1, Z3 5.1.0, `WITH_CLAM=OFF`):
- **Q2:** the two new hand tests pass, 75 assertions.
- **Q3**, first run (before the review), 0 failures:
  - formulas: 600, 158 quantified `sat` models checked on the expansion,
    1 not expanded, 634 quantifier terms refused, 265 expansions agree, 0
    differ;
  - scripts: 172 quantified models checked, 0 not expanded, 0 bad.
- **Q4:** `check_traces.py`: 20/20 counterexamples OK, 0 known
  limitations, 7/7 extra checks. The criterion said 18/18; the 2 extra are
  the new example's.
- **Q12:** `run_mwe.sh build-wt6`: 21 examples OK.

## Fresh review (2026-12-17)

`results/step-3.6-2026-12-17/review.md`, probes in `review-probes/`. No
correctness or safe-failure problem. Each finding, double-checked:

1. **Evidence gap, acted on.** Bitwuzla's second solve in `ensure_model`
   happens only when a constant is *defined* by a quantified formula and
   substituted away. [FACT] My generator did make definitions
   (`p = <Boolean>`, 40% of formulas), but of constants used elsewhere too,
   so whether they reached that step was unknown. The reviewer's other
   point, that the oracle checks only constants, does not hold: Z3 must
   give every term of the formula the value Bitwuzla's model gives it,
   including terms over constants in no assertion.
   - **Change:** a second generator (its own seed, so `formula()`'s
     formulas stay those of earlier steps) adds, to a quarter of the
     formulas, `dq = Q` or `dqx<w> = ite(Q, .., ..)`, with a fresh constant
     used nowhere else. The negated formula keeps that definition outside
     the negation. A first try drew it from the main generator: that
     shifted every later formula, and `unsat` fell from 165 to 134, under
     the fuzzer's floor of 150.
   - **Counted:** `BITWUZLA_FUZZ_BW_OPTS=log-level=1` (a new test hook)
     and a counter that reads Bitwuzla's log
     (`fuzz-resolves.log`). [OBS] `ensure_model` ran in 488 checks and
     solved again in 180, all `sat`. The rule for "solved again": the line
     after `*** ensure model` is a solver-engine line, not preprocessing
     (`solver_engine.cpp:233-265` calls `solve()` directly).
   - **Result:** 206 quantified `sat` models checked on the expansion
     (1 not expanded), 0 values that differ from Z3's, 0 disagreements;
     `units_bitwuzla` 74/74 test cases, 8,923 assertions.
2. **The design claimed too much, kept for Q5.** Memory that is a lambda
   (every state after a store in lambda mode, and the initial memory) has
   no value, before this step and after it. This step's "Not in this
   step" list says so, but Q5 removed the random check's lambda-mode
   excuse. Q5 runs in `verify_all`; if a lambda-mode harness then fails to
   reach the error, Q5 fails, and that is reported as such.
3. **For the "not checked" list.** If `ensure_model`'s second solve ever
   answered `unsat`, a release build of Bitwuzla would still report `sat`
   (`solving_context.cpp:420-428`, an `assert` only). It never happened
   (the reviewer's 706, my 180), and the adapter cannot detect it.
4. to 6. **Comment nits, fixed:** the comment names `solve()`; the log
   message says what the flag does ("under a time limit, checks run in a
   child process first"); the reason for refusing terms with a quantifier
   is corrected (an unregistered quantifier has no value: `get_value`
   returns the term, confirmed by the reviewer's `probe_getvalue.out`).

[OBS 2026-12-17] **A Bitwuzla 0.9.1 bug, found by the new definitions.**
`SolvingContext::solve` turns Bitwuzla's `Unsupported` exception into
`unknown` around the first solve (`solving_context.cpp:66-75`), but
`ensure_model`'s second solve runs outside that `try`. So "Equality over
constant arrays not fully supported yet" (`array_solver.cpp:236-241`)
escapes `check_sat` there. The adapter catches it, answers `ERROR` (a
non-answer; SeaHorn prints `unknown`), and refuses every later check until
`reset()`. Safe. The fuzzer used to count `ERROR` as a disagreement; it
now counts it apart, and fails on any `ERROR` that is not on a quantified
formula with a constant array. Seed 1: 2 such checks (formula 204 and its
negation).

## Planted bugs (Q8; 2026-12-17)

[OBS 2026-12-17] 20 planted bugs by a separate agent that had not seen
the tests (`results/step-3.6-2026-12-17/mutants_quant.py`), run with
`MUTATE_MODE=quant` on `build-wt6` (`mutation-quant.log`): **20 of 20
caught**; the unmutated run passes. Every one is caught by the unit tests
(the hand tests of Q2, the fuzzers of Q3, the scope tests of the model
guards, or the time-limit tests on quantified checks). All 20 still match the 3.8 tree exactly once (the dry run of
2026-12-17), so the full `verify_all` reruns them on the combined code.

Still to come for this step, in the full `verify_all` on the combined
3.4 to 3.8 code: Q5 (the random row, without the lambda-mode excuse), Q7
(the lit runs), Q9 (coverage) and Q11.
