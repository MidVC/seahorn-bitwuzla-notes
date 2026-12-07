# Evaluation results

Raw results behind the numbers in the journal. Each folder is one
benchmark campaign; the journal entry that reads it says what the numbers
mean.

## `bench-2026-12-02-95567415/`

Bitwuzla (`smt-bw`) against Z3 (`smt-z3`, and the older `z3` engine) on 843
tasks: SV-COMP 2026 ReachSafety BitVectors (49), Arrays (440) and AWS
(aws-c-common, 353), plus the random program p0046. SeaHorn `95567415`
(branch `bitwuzla-support`), Bitwuzla 0.9.1, Z3 5.1.0, mono BMC with bound
50, 120 s and 12 GB per run, one run at a time, on an Apple M5 (10 cores,
24 GB), macOS 26.5.2. Read in
`journal/2026-12/2026-12-02-step-4.1-benchmarks.md` ("Results").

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
