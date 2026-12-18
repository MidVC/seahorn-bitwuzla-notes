# Incremental BMC · criteria I1–I10 and pre-repair findings

[OBS 2026-12-17] Historical evidence for step 3.8. See `2026-12-17-step-3.8-incremental-bmc.md`
for the final implementation and `2026-12-18-phase-3-verification.md`
for the combined results. Earlier plans and worktree results below
refer to their original revisions.

## Pass criteria (written before the code)

- **I1 Nothing else changes.** opsem/opsem2 pass counts are not lower than
  the 3.6 run's, the formula check has 0 `DIFFERENT`, and the units pass.
- **I2 Solver-level fuzzer.** A new unit test, "random incremental
  unrolling agrees with z3": random transition systems (1-3 bit-vector state
  variables of 2-8 bits, random init, step and bad formulas from the
  existing term generator), unrolled in Bitwuzla as the engine does (steps
  kept, each bad state under an assumption literal, its negation after
  `unsat`). For every bound, Z3 decides the same bound from scratch. Pass:
  0 differing answers; Z3 accepts every Bitwuzla `sat` model (its values
  with the from-scratch formula); at least 100 `sat` and 100 `unsat`
  bound checks in the default run.
- **I3 Random loop programs.** A new script `random_loops.py` (built on
  `random_programs.py`): 150 programs (fixed seed), each with one or two
  `uint8_t` inputs and one loop whose trip count is at most 7 by
  construction. The truth comes from native runs on every input. Each runs
  with `sea bpf-inc --horn-bmc-inc-bound=16`, with smt-bw and with smt-z3,
  and `--horn-bmc-inc-check`. Pass:
  - 0 answers that differ from the truth; `unknown` on at most 5% of the
    runs per solver;
  - every `sat` harness, run natively, reaches the error;
  - 0 `INC-DIFF` lines;
  - at least 40% of the programs still have a loop head at BMC time
    (otherwise the check says little).
- **I4 Hand runs** (`scratch/inc/`, `run_inc.sh hand`, judged by
  `check_inc.py`, which also runs controls). With both solvers:
  - a loop failing at a known bound: `sat`, and the bound in the stderr line
    is that bound;
  - a safe loop with a short trip count: `unsat` "for every bound";
  - a safe loop that runs without end: `unsat` "within K visits";
  - a program without a loop: the same answer as `sea bpf`;
  - refusals: two loops, nested loops, the z3 engine, path BMC and the
    vacuity check each answer `unknown` with their warning;
  - cores, interpolants or bit-blasted files asked for: the warning, and
    the answer still right;
  - a hard loop under a 2 s time limit: `unknown`;
  - plain BMC on a loop (option off): the new warning.
- **I5 Safe failure.** Every refusal answers `unknown` (I4). A `sat` the
  confirmation does not reproduce answers `unknown`: the planted bugs must
  include at least one that makes the chain answer `sat` wrongly, and the
  hand runs must then show `unknown` and the error, never `sat`.
- **I6 Planted bugs** by an agent that has not seen the tests; the score
  is reported, and every survivor explained.
- **I7 Coverage.** Every new line is run by a test, or listed with a reason.
- **I8 Fresh review.** Each finding double-checked before acting on it.
- **I9 `verify_all`**: every row PASS, with a new `inc` row (I2 through
  the units, I3 and I4).
- **I10 Example.** `scratch/mwe/incbmc.c`, answered by `run_mwe.sh` with
  both solvers (it reads a `// Command:` line, since it needs `bpf-inc`).
- **Reported, not pass/fail:** incremental vs restarted time per bound
  (from the I3 and I4 check logs), and how often the answer at bound K
  agrees with `sea bpf --bound=K`.

## Not in this step

- More than one loop, nested loops, and loops in called functions (inlined
  ones are fine). Each is refused.
- Cores, interpolants and bit-blasted files of an incremental run.
- The direct z3 engine and path BMC.
- A comparison over a benchmark set: plan 4.2.

## A planted bug carried into this tree (2026-12-17)

[OBS 2026-12-17] A dry run of the planted bugs against wt-3.8 found that
the bug "cnf: writing check's time limit in seconds" matched 0 times,
because wt-3.8 already had it: `SolverBmc.cc` read
`w.set_timeout(limit_ms / 1000);` where wt-3.5 reads
`w.set_timeout(limit_ms);`.
- **Cause.** `results/step-3.5-2026-12-17/fixes.diff` was taken at 13:05,
  while a 3.5 planted-bug run had that bug applied in wt-3.5. The run then
  restored wt-3.5, so 3.5's own results are unaffected; only the diff, and
  the tree it was applied to (this one), carried the bug.
- **Reach.** The line sets the time limit of the extra check that writes
  bit-blasted files (`--horn-bw-write-cnf` and the like). The 3.8 checks
  never reach it: incremental BMC ignores those options with a warning, and
  the examples that write CNF set no time limit (0 / 1000 = 0).
- **Fix.** Line restored (17:52), build-wt8 rebuilt, the diff corrected
  (`fixes.diff.NOTE.txt` says why). A scan of every planted-bug text from
  four copies of the mutation script against wt-3.4, wt-3.5, wt-3.6, wt-3.8
  and the main tree found no other leftover (the other matches are older
  trees containing the text a later bug reverts to). The hand runs,
  examples and counterexample replays were rerun on the fixed build
  (`inc-3`, `mwe-2.txt`, `traces-2`).
  Results: `check_inc.py` INC PASS with 31/31 controls failing as they
  should; `run_mwe.sh` 22 files OK; `check_traces.py` 22/22
  counterexamples OK. Same as before the fix.
- **Planted bugs moved by this step.** The dry run also found 5 earlier
  bugs whose code the refactor moved (four `timeout-bmc:` bugs now in
  `applyTimeout()`, and 'cnf-fix: second check before the
  counterexample' now around `printCex()`). `RETARGETED_38` plants the
  same bugs on the new code; all 690 entries now match exactly once.
- **Lesson.** Take a diff from a tree only when no planted-bug run is
  using it.

## Review regressions and pass criteria before the repair (2026-12-17)

[OBS 2026-12-17] I1–I10 above remain the gates. In the original review
recheck (step-3.8-2026-12-17/review-probes/recheck.log), R2 and R3
disagree with a restart at visits 2–4. R4 stops at visit 2, before a
difference can be logged. An empty difference log alone cannot establish
completeness. The baseline loop run (loops-1/run.log, seed 38) failed I3
for Z3, with seven multi-head refusals plus six timeouts on array programs.

[FACT] Additional regression criteria from the review, before changes:
- R2, R3, R4 must give unknown with a diagnostic in both modes, on both
  solvers. Reject unsupported calls and stateful exit instructions before
  trying any bound. Guard against discarded prefix constraints, including
  a clear followed by new constraints. Refuse Yices before construction.
- R5 and R6 must fail at the driver with a diagnostic and no answer for
  the wrong pipeline or a missing, zero or malformed bound. Plain BMC
  through fe and horn must still give its loop warning. R7 must prove
  completeness at K=3 without counting an exit at 4. Keep the no-loop
  completeness and legacy memory checks. Retest the four survivors.
- Keep I3's inputs, solvers, limits, native oracle and 5% threshold.
  Treat disagreement in validation as unknown. Check the independent
  mutation set and review before finalizing. Preserve all prior scores.
- E2 (timeout unit test in the same translation unit) must still test
  both answers after removing the limit and both models after pop. Check
  the retry model on Bitwuzla only after the unscoped 1 ms timeout, name
  the solver in diagnostics, repeat the targeted test and run the full units.
