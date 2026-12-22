# Verification scripts for the Bitwuzla backend

The scripts behind [SeaHorn PR #618](https://github.com/seahorn/seahorn/pull/618),
with their hand-written inputs: a snapshot of the author's `URA/scratch/`
taken on 2026-12-21. The notes cite them as `scratch/...`.

`verify_all.sh` runs every check and prints one table. Its header says what
each row checks and which script runs it. The last full run and its results
are in
[the combined verification entry](../journal/2026-12/2026-12-18-phase-3-verification.md).

## Setup

The scripts use the folder above `scratch/` as their workspace and expect
SeaHorn in `seahorn/` inside it:

```sh
git clone https://github.com/MidVC/seahorn-bitwuzla-notes.git ura
cd ura
git clone -b bitwuzla-support https://github.com/MidVC/seahorn.git
```

They were written for, and run only on, one Mac (Apple Silicon). They expect:
- LLVM/Clang 18, Z3 and Boost from Homebrew, in `/opt/homebrew`;
- Bitwuzla 0.9.1 in `~/opt/bitwuzla-0.9.1` (or `$BITWUZLA_HOME`), and for the
  CNF/AIGER row a second build with AIGER in `~/opt/bitwuzla-0.9.1-aiger`
  (or `$BITWUZLA_AIGER`);
- room for build trees and results in `~/builds/seahorn` (or
  `$SEAHORN_BUILDS`), outside any synced folder;
- for the `bench` row, SV-COMP's files and a reference run: see
  [`bench/`](../bench/README.md).

[The build notes](../journal/2026-10/2026-10-14-build-configurations.md)
have the exact CMake flags.

## Running

```sh
bash scratch/build_seahorn.sh     # SeaHorn with Bitwuzla
bash scratch/run_mwe.sh           # the small examples: a quick check
CMAKE_BUILD_PARALLEL_LEVEL=3 LIT_JOBS=4 JOBS=3 \
  bash scratch/verify_all.sh --clam --coverage --sanitizers
```

The full run takes hours. `memguard.sh` runs with it and kills any `seahorn`
that uses over 3 GB, which fails the run.

`mutate_bitwuzla.py` (`verify_all.sh --mutation`) plants bugs by editing
SeaHorn's sources in place and rebuilding. Don't edit, diff or test that
checkout while it runs.

## What is here

| Files | Purpose |
|---|---|
| `verify_all.sh` | every check, in one table |
| `build_seahorn*.sh`, `run_bw_hello.sh`, `aiger_run.sh` | builds and install checks |
| `run_*.sh` with `check_*.py` | one feature each: the first runs it, the second judges the logs |
| `random_programs.py`, `random_loops.py`, `check_inc_bounds.py` | generated programs and small systems, against independently computed answers |
| `mutate_bitwuzla.py`, `coverage_bitwuzla.sh`, `run_sanitizers.sh` | planted bugs, line coverage, sanitizers |
| `bench_*`, `run_bench.sh` | the benchmark, the same scripts as in `bench/` |
| `mwe/`, `inc/`, `cnf/`, `vacuity/`, `timeout/`, `localsearch/`, `memmodels/`, `options/` | inputs |

Not included: build logs, old test output, superseded versions of the plan,
and two helper scripts that had done their job. A few notes and comments
still cite those.
