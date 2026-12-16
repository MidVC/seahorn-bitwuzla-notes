# Benchmark scripts

These scripts produced `../results/bench-2026-12-02-95567415/`. That run
compared SeaHorn's mono BMC with Bitwuzla (`smt-bw`) and Z3 (`smt-z3`,
and the older `z3` engine) on 843 tasks:
- SV-COMP 2026's BitVectors (49) and Arrays (440);
- AWS C Common (353);
- the random program p0046.

What the numbers mean is in `../results/README.md` and
`../journal/2026-12/2026-12-02-step-4.1-benchmarks.md`.

The four Python scripts are the exact files that ran. `run_bench.sh`
differs only in how it finds the other scripts and the SeaHorn checkout.
`setup.sh` is new: it scripts the setup that was done by hand.

| File | What it does |
|---|---|
| `setup.sh` | Fetches SV-COMP's files at tag `svcomp26` (only the folders used, about 110 MB) and puts `p0046.c` and the published manifest next to them |
| `bench_manifest.py` | Writes the fixed set (the manifest), with each task's verdict, data model, and the SHA-256 of its files. Not needed to rerun: `setup.sh` copies the published one |
| `run_bench.sh` | Runs the parts below in order |
| `bench_run.py` | Does the work for each part: checks hashes, runs the front end, runs each solver with a time and memory limit, writes one row per run |
| `bench_check.py` | Judges a run (BENCH PASS or FAIL) and prints the tables |
| `bench_controls.py` | Tests the checker: each control spoils a copy of a run, and the checker must catch it |
| `p0046.c` | The random program (our own generator, seed `verify`, program 46) |

## What you need

- **macOS.** The run was on an Apple M5 with macOS 26.5.2. The scripts
  are not tested on Linux, and two things are known to break there:
  - `bench_run.py` reads peak memory from `ru_maxrss` as bytes, but Linux
    reports kilobytes. The `rss` column and the checker's memory check
    would be off by a factor of 1024.
  - The machine report calls `sysctl` and `sw_vers`, which Linux doesn't
    have, so the run stops.
- **SeaHorn** from
  [MidVC/seahorn](https://github.com/MidVC/seahorn/tree/bitwuzla-support),
  branch `bitwuzla-support`, commit `95567415`:
  - built with Bitwuzla 0.9.1 and Z3 5.1.0;
  - installed so that `$SEAHORN_BUILDS/build/run/bin` holds `sea` and
    `seahorn` (`SEAHORN_BUILDS` defaults to `~/builds/seahorn`);
  - `seahorn --version` should print both SeaHorn's commit and Bitwuzla's
    version.

  The build is described in
  `../journal/2026-10/2026-10-14-bitwuzla-build-and-link.md` and
  `../journal/2026-10/2026-10-14-build-configurations.md`.
- **LLVM 18:** `clang-18` and `llvm-dis` in `$LLVM_BIN`. The default is
  Homebrew's `/opt/homebrew/opt/llvm@18/bin`.
- **Python 3 and git.**

## Running it

```sh
cd bench
bash setup.sh                    # into $SEAHORN_BUILDS/bench, or give a folder
OUT=/a/new/folder bash run_bench.sh
python3 -I bench_check.py $SEAHORN_BUILDS/bench/manifest-svcomp26.tsv /a/new/folder \
  --limit 120 --explained ../results/bench-2026-12-02-95567415/bench_explained.tsv \
  --formulas formulas --models models --slow-limit 300 \
  --confirm confirm --confirm-limit 600
```

Pass `--repeat repeat` to the checker as well to include the repeat
pass. The published run fails that check, for the reasons the journal
gives.

`run_bench.sh` runs these parts. To run only some of them, name them,
for example `bash run_bench.sh prepare timed`.

| Part | What it runs | Time on the M5 |
|---|---|---|
| `prepare` | The front end, once per task, 4 at a time | about 15 min |
| `timed` | Each of the 3 solvers on each task, 120 s each, one run at a time | 11 h |
| `formulas` | `smt-bw` with the formula check (Z3 proves that each formula given to Bitwuzla equals Z3's own encoding of it), 300 s, 4 at a time | 2.2 h |
| `models` | `smt-bw` with Bitwuzla's `check-model=1` on each task it answered `sat` | 4 min |
| `confirm` | `smt-z3` for 600 s on each task only `smt-bw` decided | 1.4 h |
| `repeat` | 50 tasks again, all 3 solvers, to measure repeatability | 1.5 h |

Settings, all optional:
- `IDS=FILE`: only the tasks listed in the file (one id per line,
  as in the manifest's first column). Use this for a quick try.
- `LIMIT` (default 120): seconds per timed run.
- `JOBS` (default 1): timed runs at a time.
- `SLOW_JOBS` (default 4): runs at a time for the other parts.
- `CONFIRM_LIMIT` (default 600): seconds per run in the `confirm` part.
- `MANIFEST` (default `$SEAHORN_BUILDS/bench/manifest-svcomp26.tsv`): the
  fixed set.
- `SEAHORN_SRC` (default `../seahorn` next to the scripts): the SeaHorn
  checkout. It is used only to name the default `OUT` folder.

**Before it runs anything,** each run checks every task file and input
against the manifest's hashes. A wrong checkout stops it instead of
quietly changing the set.

**If a run is interrupted,** run the same command again: runs already in
the tables are skipped. A rerun with different settings is refused, so
one table never mixes settings.

**For a long run,** start it inside `tmux` or `screen`, so closing the
terminal doesn't stop it.

SV-COMP's files are only read, hashed and compiled here, never run. The
Python scripts run with `-I`, so nothing in the working folder can change
what they import.

## Comparing with the published run

- **Answers:** compare the checker's `BENCH table` lines with
  `../results/bench-2026-12-02-95567415/check-untimed.txt`, or compare
  `timed.tsv` row by row.
- **What can differ:**
  - **tasks near the 120 s limit:** solved in one run and not in another;
  - **times:** on another machine;
  - **a few runs even on the same machine:** SeaHorn builds a slightly
    different, equivalent formula from run to run. p0046 with Z3 is the
    clearest case.

  No task got both `sat` and `unsat`, from any solver in any run, so a
  task whose answer flips between `sat` and `unsat` is a real problem.

**Tested on 2026-12-16** on the same machine:
- `setup.sh` into an empty folder fetched the same commit (`7efe28dd`).
  `bench_manifest.py` on that checkout wrote a manifest identical to the
  published one (SHA-256 `b298bf83…`).
- `run_bench.sh prepare timed`, on 4 tasks (one per group, both `sat` and
  `unsat`), matched the published tables: the same front-end inputs,
  answers and solver order. The checker printed BENCH PASS.
- The checker command above, on the original run's folder, printed
  exactly `check-untimed.txt`.
