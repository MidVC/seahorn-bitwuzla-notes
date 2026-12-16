# Evaluation results

Raw results behind the numbers in the journal. Each folder is one
benchmark campaign; the journal entry that reads it says what the numbers
mean.

## `bench-2026-12-02-95567415/`

Bitwuzla (`smt-bw`) against Z3 (`smt-z3`, and the older `z3` engine) on 843
tasks: SV-COMP 2026's BitVectors (49) and Arrays (440) from ReachSafety,
and AWS (aws-c-common, 353) from SoftwareSystems, plus the random program
p0046. SeaHorn `95567415`
(branch `bitwuzla-support`), Bitwuzla 0.9.1, Z3 5.1.0, mono BMC with bound
50, 120 s and 12 GB per run, one run at a time, on an Apple M5 (10 cores,
24 GB), macOS 26.5.2. Read in
`journal/2026-12/2026-12-02-step-4.1-benchmarks.md` ("Results").
The scripts that produced it, and how to rerun it, are in `../bench/`.

### Results in short

**Solved** (`sat` or `unsat` within 120 s; `smt-z3` and `z3` gave the same
class on every task):

| Group (tasks) | Bitwuzla | Z3 |
|---|---|---|
| AWS (353) | **315** | 288 |
| Arrays (440) | 330 | **331** |
| BitVectors (49) | 39 | 39 |
| p0046 (1) | 0 | **1** |
| All (843) | **684** | 659 |

No task got both `sat` and `unsat`, from any solver in any run.

**Times.** `solve` in the run tables is SeaHorn's own `BMC.solve` timer:
CPU seconds of the solver call, without compiling or the front end. Summed
over the 647 tasks all three solved, so each row compares the same
programs:

| Group (tasks) | Bitwuzla | Z3 (`smt-z3`) | Z3 (`z3` engine) |
|---|---|---|---|
| AWS (288) | **59.5 s** | 94.4 s | 98.0 s |
| Arrays (320) | 488.9 s | **446.6 s** | 448.3 s |
| BitVectors (39) | **71.9 s** | 92.9 s | 92.8 s |
| All (647) | **620.3 s** | 633.9 s | 639.2 s |

- On 589 of the 647 tasks both solvers took under 1 s; the median is about
  0 for all three.
- On the other 58, Bitwuzla was faster on 39 and Z3 (`smt-z3`) on 19: AWS
  9 of 17, Arrays 25 of 35, BitVectors 5 of 6. In Arrays Bitwuzla wins
  more tasks but loses in total, because of a few large losses
  (`array-fpi/sina4` 95.6 s against 5.3 s, `array-fpi/res2o` 68.2 against
  9.2, `array-crafted/zero_sum_const_m3` 38.4 against 4.5). Its largest
  wins: `array-crafted/zero_sum_const_m4` 42.4 against 116.9,
  `array-fpi/indp5f` 12.9 against 63.7.
- Time-outs (not in the time table): Bitwuzla 83, each Z3 engine 110. So
  Bitwuzla's lead comes mostly from finishing more tasks, 27 more in AWS,
  rather than from being much faster on tasks both finish.
- One run per task. Run again, 50 tasks differed by a median 1.4% in
  time, but a single task can move more, because SeaHorn builds a slightly
  different formula from run to run. Not measured yet: a score that counts
  time-outs (PAR-2), cactus plots, longer limits, and Bitwuzla's other
  configurations.

| File | What it holds |
|---|---|
| `manifest-svcomp26.tsv` | The fixed set: each task's group, SV-COMP verdict, data model, and the SHA-256 of its task file and input (sv-benchmarks tag `svcomp26`). Its own SHA-256 is `b298bf83…`. |
| `fe.tsv` | The front end (compile, then `sea bnd-fe`) per task: `ok`, `timeout` or `error`, the target triple, the input's hash. |
| `timed.tsv` | The timed runs: one row per task and solver (2529). |
| `formulas.tsv` | `smt-bw` again with the formula check (every formula compared with Z3's own encoding), 300 s. |
| `models.tsv` | Every task `smt-bw` answered `sat`, again with Bitwuzla's `check-model=1`, 300 s. |
| `confirm.tsv` | The 37 tasks only `smt-bw` decided, `smt-z3` again for 600 s. |
| `repeat.tsv` | 50 tasks run again with all three solvers (repeatability). |
| `classes.txt` | The class the checker gave each timed run. |
| `*-settings.txt`, `*-ids.txt`, `*-machine.txt` | Each pass's options, task list, and the machine's load before and after. |
| `bench_explained.tsv` | The 15 `sat` answers on safe tasks that were explained by hand (SeaHorn's model of the program, not a solver). |
| `check-untimed.txt` | The checker on all passes but the repeat: **BENCH PASS**. |
| `check-repeat.txt` | The same with the repeat: **BENCH FAIL**, the 4 repeatability problems the journal records (no answer changed). |

Columns of the run tables: `killed` is `time`, `mem` or `-`; `rc` the exit
code; `answers` what SeaHorn printed; `wall` seconds; `bmc` and `solve`
SeaHorn's own `BMC` and `BMC.solve` times (user CPU seconds); `dag` the
formula's size; `rss` peak resident memory in bytes; `load` the 1-minute
load when the run started. `log` names a log file that is not here.

Not here, because of size (465 MB in all) or licence: the run logs and
formula files (`runs/`), the rewritten task files (`tasks/`, copies of
SV-COMP's files), and the per-task evidence for the explanations (`b4/`).
They stay on the machine that ran them. The checker outputs were
regenerated from these tables on 2026-12-07 (the originals were in a
temporary folder); they match the journal's numbers. Paths to the home
folder are shortened to `~`.

## `verify-2026-12-06-2316-95567415-summary.md`

The table printed by the full verification run (`verify_all`) on the same
commit, 2026-12-06 23:16 to 2026-12-07 13:37: **VERIFY ALL: PASS**, every
row, with the planted-bug score (382 of 405 caught, 0 unexplained).
