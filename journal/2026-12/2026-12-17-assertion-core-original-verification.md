# Assertion cores · original coverage, mutation results and guard failure

[OBS 2026-12-18] Historical evidence for step 3.3. See `2026-12-16-step-3.3-assertion-cores.md`
for the final implementation and `2026-12-18-phase-3-verification.md`
for the combined results. Earlier plans and worktree results below
refer to their original revisions.

## Planted bugs (C8; 2026-12-16)

[OBS 2026-12-16] 41 planted bugs (`MUTATE_MODE=cores`) by a separate agent
that saw only the source (25 first, then revised for the reviewed code,
with 16 more for it), run against the units' cores, script-fuzzer and
engine-option cases, then `run_cores.sh hand` judged by `check_cores.py`
(QUICK). Logs: `mutation-cores.log`, `mutation-cores-rerun.log` in the
step's results folder.
- **First run: 33 killed, 8 survived.** Two lessons from it:
  - **A flaky hand run of mine.** `memset-z3-killed` killed the direct Z3
    engine after 10 s, but that engine takes 9.7 s to print its answer on
    this RUN line (measured twice), so it failed at random: it alone
    "killed" 3 bugs, two of them in code that engine never runs. It now
    kills at 60 s (answer at about 10 s, its core at about 387 s). It can
    only have given false kills, never false survivals.
  - **Four survivors showed gaps in the hand runs,** now filled, each with
    a negative control: a run that answers unknown (`calloc.02.ll` RUN 1:
    no core may be asked for), a run with `--horn-bmc-solver-timeout=2`
    (the smaller limit must apply to the core's check), a check file that
    already holds a line (it must be appended to), and no error about
    cores in any hand run's output.
- **Rerun of those 7 with the new hand runs:** the 4 survivors killed;
  of the 3 flaky kills, 1 killed again for real ("answer not flushed
  before z3 core", now caught at 60 s), 2 survived.
- **Total: 35 of 41 killed, 6 survived**, each explained (listed in
  `verify_all.sh`'s `KNOWN_EQUIVALENT`):
  - "engine core after unknown", "engine overwrites out", "solver limit
    not restored": BmcPass asks the engine for a core only after unsat,
    passes an empty vector, and checks nothing after it. No unit test can
    reach `SolverBmcEngine` (it needs an operational semantics), so these
    guards are defences no current caller exercises.
  - "fallback gives nothing": the fallback runs only if Bitwuzla gives an
    empty core, a term not asserted, or throws, never seen (R5: Bitwuzla
    returns only original assertions). It is safe even with the bug: an
    empty core makes the engine give no core.
  - "unconfirmed core accepted": needs the check of the core alone (full
    preprocessing, a subset of the formula) to run out while the harder
    check with cores on did not; no such input found.
  - "N counts repeated constraints": N is only reported (and used in the
    hand check that a core is smaller than its formula); no formula tried
    has a repeated constraint.
- The memory guard acted twice, as meant: "DAG size decides printing" and
  "placeholder condition inverted" print the huge memset constraint in
  full; the guard killed seahorn at 3.1 GB and the hand check failed.

## Coverage (C9; 2026-12-16)

[OBS 2026-12-16] From `verify_all`'s coverage row
(`verify-2026-12-16-2033-95567415+7-changed-files/coverage/uncovered.txt`):
line coverage 95.34% (95.74% before 3.3), 133 lines not run (96 before).
Of the 37 more:

- **Listed now only because 3.3 added `BmcPass.cc` and `SolverBmc.cc` to
  the files reported on their changed lines.** These are older lines, run by
  other rows in the main build; the coverage build has no clam, runs
  `smt-bw` only, and sets no time limit:
  - `BmcPass.cc:292-293` (the direct Z3 engine ignores
    `--horn-bmc-solver-timeout`): the timeout row checks this warning
    (`check_timeout.py`, "ignored by the direct z3 engine").
  - `BmcPass.cc:328-330` (the limit passed to the engine): the timeout
    row's `factor.c` runs with a 5 s limit.
  - `BmcPass.cc:331-333` ("this solver cannot limit its checks"): every
    solver built here can (Z3, Bitwuzla); only one without
    `set_timeout`, such as Yices (not built), reaches it.
  - `BmcPass.cc:342-344` (path BMC ignores the option): path BMC needs
    clam; the timeout row checks the warning in `build-clam`.
  - `SolverBmc.cc:46` (`#endif` of the Yices branch): Yices is not built.
- **New in 3.3, run in the main build by the cores row but not in the
  coverage build:**
  - `BmcPass.cc:468, 471` (the direct Z3 engine's core, with the flush
    added): the cores row runs that engine's cores on the lit lines and in
    the hand run `cores-z3`.
  - `BmcPass.cc:576` (no check file): the cores row's first lit run has
    `--log=bmc_core` without `--horn-bmc-check-core`; every coverage run has
    one.
  - `SolverBmc.cc:100` (the solver's limit is the smaller): the hand run
    `cores_slow-solver` (`--horn-bmc-solver-timeout=2`).
- **New in 3.3 and run by no test (defences no current input reaches):**
  - `BmcPass.cc:581-583`: the check file cannot be opened.
  - `SolverBmc.cc:95`: the engine is asked for a core after an answer other
    than unsat; `BmcPass` asks only after unsat (the planted bug "engine core
    after unknown" survived for this reason).
  - `SolverBmc.cc:105-106`: the second check answers sat after unsat, which
    needs one of the two answers to be wrong.
  - `SolverBmc.cc:112`: an empty core; the adapter's fallback gives every
    assertion instead, and Bitwuzla never gave one.
  - `SolverBmc.cc:119`: a solver that gives cores of assertions but cannot
    be checked alone; only Bitwuzla gives them.
  - `SolverBmc.cc:125, 127`: the core alone is sat (a wrong core) or not
    decided; never seen (the cores row's lit runs gave 171 cores and no
    `NO-CORE` line).
  - `BitwuzlaSolverImpl.cc:782-798` (11 lines): the fallback, every
    assertion, when Bitwuzla's core is empty, names a term that was not
    asserted, or throws. Bitwuzla maps its core back to the assertions
    (`solving_context.cpp:147-166`) and never did any of these in the units,
    the script fuzzer (4700 cores) or the lit runs (C2, C6).

## Final `verify_all` (C11, C7; 2026-12-17)

[OBS 2026-12-17] `verify_all.sh --clam --coverage --mutation --sanitizers`
on the 3.3 code (uncommitted, `95567415` + 7 files), results in
`verify-2026-12-16-2033-95567415+7-changed-files/`: every row PASS
except `memguard`, which is FAIL (4 processes killed, none of them an
unmutated run; below). **This run does not meet C11.**
- **C7, the default unchanged: met.** Against the last run
  (`verify-2026-12-06-2316-95567415`), the `smt-bw` numbers are the same
  except where 3.3 added inputs or changed the fuzzer (C2); the other
  differences are times or Z3's answers:
  - **Identical rows:** build, traces, cex, selector, detection, answers,
    formulas, memmodels, options, suites, clam.
  - **Same `smt-bw` numbers; only times or Z3's answers moved:**
    - timeout: p0046 under a 10 s limit, solving 10.0 s then 9.9 s;
    - localsearch: one time, 4.97 s then 4.98 s (and the results path);
    - vacuity: `smt-z3` VAC-OK 233 then 231, VAC-UNKNOWN 30 then 32;
    - random: `smt-z3` OK 251 then 249, UNKNOWN 20 then 22;
    - bench: the direct Z3 engine's `p0046`, sat in 1.54 s then a 30 s
      timeout (Z3's time on p0046 varies from run to run; it timed out in
      4 of 8 tries on 2026-12-02). The `smt-bw` and `smt-z3` tables are
      identical; "25 answers equal to the reference" (26 before) and "40
      definite answers" (41) follow from that one task.
  - **Moved because 3.3 added inputs:**
    - examples and smtlib: 18 files, not 16 (`cores.c`, `cores_slow.c`);
    - selfcheck: 416 files, not 414. Model run: 2 more unsat. Core run:
      1 more unsat (`cores.smt2`, 0.24 s) and 1 more unknown
      (`cores_slow.smt2`, which runs out the 60 s limit with cores on; that
      example exists to make the core check slow, and its plain check is
      unsat);
    - units: 65 test cases (one new). The engine-option scripts now turn
      cores of assertions on midway (C2): the same number of checks per
      configuration and 0 disagreements, but the count of assumption cores
      moves by at most 8 of about 650 (A 675 then 676, ..., F 736 then
      728). [HYP] Cores change Bitwuzla's preprocessing (plan 1.8), so a
      few checks move between unsat and unknown; not checked one by one.
    - mutation: 418/446, not 382/405 (41 cores bugs added).
  - **coverage:** 95.34%, not 95.74%; the 37 more lines are listed in C9
    above.
- **Earlier planted bugs retargeted before the run's mutation phase.** A dry
  run of every planted bug against the 3.3 code (each pattern must occur
  exactly once) found 4 earlier ones that no longer matched: 'interface:
  assumption check keeps generation' (its two lines now occur twice, since
  `enable_assertion_cores()` starts the same way), 'interface2: reset keeps
  cores flag' and 'interface2: reset leaves option on' (`reset()` now also
  clears `m_assertion_cores`), and 'timeout-bmc: setTimeout ignores the
  result' (the engine's `setTimeout()` now remembers its limit). Each was
  retargeted with the same bug on the new text (`RETARGETED_33` in
  `mutate_bitwuzla.py`), on 2026-12-16 at about 21:15, while the run was
  still in its first rows and before its mutation phase read the script.
  Without this the row would have failed with 4 "did not match the source".
- **Sanitizers:** PASS: 0 UBSan reports (0 in the Bitwuzla files), the signed-overflow control gave 1 report, UBSan lit and random runs as in the default, Guard Malloc units 65/65. The Guard Malloc run of the units took
  about 2 h 05 min (22:01 to 00:06) (22 min on 2026-12-06): the script fuzzer now asks for
  cores of assertions, each a second check, and Guard Malloc makes every
  allocation slow.
- **Mutation:** PASS: 418 of 446 caught, every survivor explained (the list of known
  equivalent bugs, and the 6 cores survivors of C8), 0 that did not build
  or did not match. The cores bugs: 35 of 41 caught, the same 6 survivors
  as in C8. Two of the 35, 'cores: DAG size decides printing' and 'cores:
  placeholder condition inverted', were caught because the memory guard
  killed their seahorn (exit 247): each brings back the printer's blow-up.

- **memguard: FAIL.** The guard (`scratch/memguard.sh`, added on
  2026-12-16 after the Mac ran out of memory) killed 4 seahorn processes
  over 3 GB:
  - 2 were not part of this run: the 3.4 planted-bug run that ran at the
    same time in `build-wt` (the bug 'itp: engine ignores the solver
    limit'). The guard watched every seahorn on the machine.
  - 2 were this run's own planted bugs, the two above. The kill is how
    they were caught.
  - No unmutated run was killed.
  The rule is that every row passes, and it stays as written: this run
  does not meet C11. Changes to the tool, for later runs: the guard
  watches only the run's own build (`MEMGUARD_ONLY`), and a kill during
  the planted-bug phase counts for that bug (caught), not against the
  row. C11 is left to the next full `verify_all` on the combined code.
