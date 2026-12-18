# Assertion cores · printing, review and lit evidence

[OBS 2026-12-18] Historical evidence for step 3.3. See `2026-12-16-step-3.3-assertion-cores.md`
for the final implementation and `2026-12-18-phase-3-verification.md`
for the combined results. Earlier plans and worktree results below
refer to their original revisions.

## Built (2026-12-16, uncommitted on bitwuzla-support at first)

[FACT] As in `2026-12-16-assertion-core-design-and-criteria.md`, with these details (branch bitwuzla-support):
- `Solver::enable_assertion_cores()` (`Solver.hh`), default false.
  Bitwuzla's (`BitwuzlaSolverImpl.cc`) is `changed()`, `enableCores()`,
  then the flag; `reset()` clears the flag. `unsat_core()` after a plain
  check gives `assertionCore()` only with the flag on.
- `assertionCore()` maps Bitwuzla's core terms back to the asserted Exprs
  through `m_terms`/`m_assertions` (each term once, first occurrence,
  assertion order). The fallback to every assertion (with an `ERR` line)
  covers an empty core, a term that is not an assertion, and an exception.
- `SolverBmcEngine::unsatCore()` (`SolverBmc.cc`) returns "" with the core,
  or the reason there is none: "the last answer was not unsat", "this
  solver gives no cores of assertions", "with cores on, the check answered
  sat|unknown|error", "the solver gave an empty core". `result()` keeps
  `solve()`'s answer.
- `BmcPass.cc`: `printSolverCore()` runs under `LOG("bmc_core", ...)` and
  only after UNSAT. The hidden `--horn-bmc-check-core=FILE` appends one
  line per core. **Format changed from the design:** each line also gives
  the time of `unsatCore()` (the second check plus the core) in ms, so C6
  can report it: `CORE-UNSAT k of n T ms` (or `CORE-SAT`, `CORE-UNKNOWN`;
  Z3 checks with a 60 s limit), or `NO-CORE T ms reason`.
- Tools: `scratch/run_cores.sh` (parts `lit`, `hand`), `scratch/check_cores.py`
  (9 lit and 8 hand negative controls; `QUICK=1` checks `hand` only),
  `SAVE_OUTPUT=DIR` in `rerun_lit_tests.py` (each RUN line's output, so a
  core can be matched to its check line), a `cores` row in `verify_all.sh`
  and the cores counts in its `units` row, `MUTATE_MODE=cores` in
  `mutate_bitwuzla.py` (25 planted bugs by a separate agent, copied
  unchanged), and `BmcPass.cc` and `SolverBmc.cc` in coverage's `CHANGED`
  list (with `--log=bmc_core --horn-bmc-check-core` on its smt-bw lit run
  and two hand runs that get no core).

## A core too large to print took the Mac's memory (2026-12-16)

[OBS 2026-12-16] The first lit run with `--log=bmc_core` on smt-bw made the
Mac (24 GB) run out of memory: over 70 GB in use, and it had to be
restarted. Probed one RUN line at a time under a watchdog (3 GB cap):
- **Which:** `opsem/memset.symbolic.unaligned.unsat.ll` RUN 1 and 2 and
  `opsem/muchang.gstr.ll` RUN 3 (`--horn-bv2-word-size=8
  --horn-bmc-tactic=smtfd`). Every other opsem RUN line finished. lit runs
  10 tests at a time, so these grew together.
- **Where:** not in solving. Without cores, memset RUN 1 answers `unsat` in
  0.2 s; with `--log=bmc_core` it prints `CORE BEGIN` and four small
  constraints, then passes 3 GB within 5 s while printing the fifth.
- **Why:** [FACT] Expr's printer writes a shared subterm out every time it
  is used, so a constraint with much sharing prints in time and space
  exponential in its DAG. The fifth constraint has 349 nodes as a DAG and
  more than 100,000 as a tree. `treeSize()` (`ExprUtil.cc:82`) walks the
  tree, so it would blow up too.
- **Fix (BmcPass.cc, branch bitwuzla-support):** `printsWithin()` counts a
  constraint's tree size over its DAG, each node once, saturating at
  100,001, without recursion. A constraint over 100,000 nodes is printed as
  `(not printed: N nodes as a DAG, more than 100000 as a tree)`. The core
  is still checked whole by Z3. After the fix: memset RUN 1 `unsat`,
  `CORE-UNSAT 5 of 8`, 200 MB peak, 13 s (Z3's check); RUN 2 `CORE-UNSAT 5
  of 8`; muchang RUN 3 `CORE-UNKNOWN 29 of 38` (Z3's 60 s limit), 232 MB.
- **The Z3 engine prints its cores the same way** (`BmcPass.cc`, upstream
  code, left as it is). On memset RUN 1 it did not get as far: its minimal
  core took over 120 s.
- **So it cannot happen again unseen:** `scratch/memguard.sh` kills a
  seahorn over 3 GB, or the largest while all of them are over 12 GB, and
  logs it. `run_cores.sh` and `verify_all.sh` run it the whole time:
  `check_cores.py` fails on any kill (and on a missing log; two new
  controls), and verify_all has a `memguard` row. `run_cores.sh` also runs
  lit with 4 workers (`LIT_JOBS`, new in `run_baseline_0.2.sh`). Checked
  on a test program named `seahorn` that grows 100 MB every 0.2 s: killed
  at 901 MB with a 500 MB cap, and with a 900 MB total cap two copies were
  killed, the larger first.

## Fresh review (C10: fresh agent, 2026-12-16)

The agent saw the plan's text, the design, the whole diff (source and unit
tests) and the row's scripts, not the criteria or these notes. Its probes
are in `~/builds/seahorn/results/step-3.3-2026-12-16/review-probes/`; mine
in the session's scratchpad. Each finding checked before acting:

- **R1 (wrong answer): asking for a core could lose an `unsat` already
  decided.** [OBS 2026-12-16] Confirmed myself: `scratch/mwe/cores_slow.c`
  (`assume(a == b); sassert(a*c == c*b)`, 32-bit) answers `unsat` in 0.2 s
  without `--log=bmc_core`; with it, still running at 45 s and stdout
  empty when stopped. Two causes:
  - `outs()` is buffered into a file or pipe, and nothing flushed it
    before the second check;
  - [FACT] with cores on, Bitwuzla turns off variable substitution (and
    other preprocessing), so the second check can be far harder than the
    first: here it must prove multiplication commutative on two 32-bit
    multipliers, which it did not finish. That check had no limit.
  The design's claim "no new path can change an answer" was wrong for a
  run that is stopped. **Fixed:** the answer is flushed before the core's
  checks (both engines); a new hidden option `--horn-bmc-core-timeout`
  (sec, default 60, 0 none) limits each of them, the smaller of it and
  `--horn-bmc-solver-timeout` applying; a check that runs out gives
  NO-CORE and the answer stays. Shown: with a 3 s limit, `unsat`, then
  `NO-CORE 3000 ms with cores on, the check answered unknown`, exit 0; with
  `--horn-bmc-solver-timeout=2`, 2000 ms; with no limit, killed at 10 s,
  `unsat` is on stdout. Both are now hand runs (`cores_slow`,
  `cores_slow-killed`) with controls.
- **R2 (check that cannot fail): `check_cores.py` accepted NO-CORE for any
  reason**, such as "the check answered sat" (Bitwuzla contradicting
  itself). Confirmed by reading. **Fixed:** in the lit run, only a limit
  running out ("... answered unknown") is accepted; and when the check with
  cores on answers sat, the engine now logs an error that one of the two
  answers is wrong. Three new controls.
- **R3: CORE-UNKNOWN accepted.** True, and as C6 says: counted and
  explained. Kept, not made a problem: Z3 runs out of its 60 s on some
  cores (e.g. muchang RUN 3). The checker now lists each such RUN line so
  every one can be explained below.
- **R4: other gaps in the lit checks** (confirmed by reading): exit codes
  not compared; the adapter's fallback error not judged; no lower bound on
  real cores; a misleading message when there are none. **Fixed:** each
  RUN line's exit code must equal the default run's; any error about cores
  in an output is a problem; CORE-UNSAT on at least 90% of the unsat RUN
  lines (new, set here before the run); separate messages. Controls for
  each.
- **R5 (possible wrong core): the adapter's guard checks the wrong thing.**
  [FACT] Bitwuzla returns only original assertions after a plain check
  (`preprocessor.cpp:161-210`, `assertion_tracker.cpp:38-68`), so
  "names a term not asserted" cannot happen; a processed assertion whose
  origin is lost is dropped without a word in release builds, which would
  give a core too small. Bitwuzla's own `check-unsat-core` is no fix: it
  re-solves the core in a context without our terminator
  (`check_unsat_core.cpp:36-45`), so it ignores time limits (the R1
  hazard again), and it accepts unknown. **Fixed instead:** the engine
  checks the core alone in a fresh Bitwuzla, under the same limit, and
  gives it only if that answers unsat ("the core alone answered ..."
  otherwise; an error if sat). The old guard stays as a defence; its
  dead branch is listed in coverage.
- **R6 (load, memory): a timed-out rerun left seahorn running**, since
  `subprocess.run` kills only the `sea` wrapper. Confirmed on a stand-in.
  **Fixed in `rerun_lit_tests.py`:** each RUN line runs in its own session
  and a timeout kills the group (tested: the grandchild is gone). This may
  also have added to the memory incident: the reviewer's own probe 08b
  could have left a seahorn running the never-ending check.
- **R7 nits:** the header comment of `enable_assertion_cores()` fixed (no
  new instance if cores are on already); N in "K of N" now counts distinct
  constraints, like K; the unit fuzzer now requires 0 fallback cores and
  the units row reports every count. Not changed: `--horn-bmc-check-core`
  is ignored without a warning outside the generic engine with
  `--log=bmc_core` (testing option); opsem and opsem2 share `bw/check/`
  (no names collide; the checker would flag a stray file).

## Results: SeaHorn's tests with cores on (C5, C6; 2026-12-16)

[OBS 2026-12-16] `run_cores.sh lit hand` on the build after the review,
judged by `check_cores.py`: **CORES PASS**, 32 of 32 negative controls
fail as they should; the memory guard killed nothing. Results in
`~/builds/seahorn/results/step-3.3-2026-12-16/try3/` (`check.log`). The
whole run took 376 s with 4 lit workers.
- **C5, answers unchanged:** every RUN line of opsem and opsem2 answers as
  in the default smt-bw run, with the same exit code, and lit's results
  are the same: 0 different.
- **C6, every core checked:** 171 RUN lines answer unsat. 170 have
  `CORE-UNSAT` (Z3 finds the core unsat alone), 1 `CORE-UNKNOWN`, 0
  `NO-CORE`, 0 `CORE-SAT`.
  - **The CORE-UNKNOWN:** `opsem/muchang.gstr.ll` RUN 3 (`--horn-bv2-word-size=8
    --horn-bmc-tactic=smtfd`), core 29 of 38: Z3 does not decide the core
    in its 60 s. The core was printed only because a fresh Bitwuzla found
    it unsat alone (the confirm step from R5), and the formula is hard for
    Z3 here: the direct Z3 engine takes 95 s for its own minimal core on
    this RUN line.
  - **Sizes (reported, not judged):** all 171 cores are smaller than their
    formula: 679 of 1922 constraints in all (35%). Against the direct Z3
    engine's minimal cores on the same RUN lines: the same size on 147,
    larger on 23, never smaller; 1 RUN line has no Z3 core
    (`memset.symbolic.unaligned.unsat.ll` RUN 1: the Z3 engine's minimal
    core takes about 387 s, past the rerun's 120 s).
  - **Time to get the cores** (the check with cores on, plus the check of
    the core alone): 1504 ms for all 171, at most 1067 ms for one.
  - 8 constraints were too large to print as a tree and were printed as
    `(not printed: ...)` lines.
- [FACT] **Correction to the design:** Expr's printer writes an n-ary
  operator (`[&& ... ]`) over several lines, indented, so a core is not
  "one constraint per line", in either engine. The first full check
  counted lines and flagged 17 RUN lines (e.g. a core of 14 constraints in
  68 lines); `check_cores.py` now counts constraints (a constraint starts
  at a line that is not indented and does not start with `]`). Two
  controls also had to be fixed, both found by that first full run: the
  "no Z3 engine core" check now applies to each suite (blanking opsem's
  answers alone was not caught, since opsem2 still had Z3 cores), and the
  "answer lost when killed" control now finds `unsat` on the log's first
  line.
