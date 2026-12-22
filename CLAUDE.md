# Project: Bitwuzla backend for SeaHorn (URA, Fall 2026)

Add optional Bitwuzla support to monolithic bit-vector BMC through
`solver::Solver`. Check answers, models, cores and traces against Z3.

`URA/research-notes/` is public on branch `main` since 2026-10-29 at
https://github.com/MidVC/seahorn-bitwuzla-notes. Keep secrets and private
details out. Commit and push note changes only when the user asks.
Follow `URA/AGENTS.md` and read the skill for markers, triggers and corrections
in `URA/better-than-fish/plugins/better-than-fish/skills/better-than-fish/SKILL.md`.

## Reading and recording

- Latest digest `weekly/2026-W51.md` (2026-12-18). See `sessions.md` for the
  investigation index and `loose-ends/parked.md` for open questions.
- Cite `seahorn/<path>:<line>` and the relevant commit. Mark branch-only
  citations “(branch bitwuzla-support)”. Keep source facts (`[FACT]`),
  proposals (`[HYP]`) and individual runs (`[OBS YYYY-MM-DD]`) distinct.
- Each `[EMP]` about solver behavior or speed needs a SeaHorn commit, solver
  versions and relevant options including `WITH_CLAM`, Yices and `--horn-bv2`.
- On “baseline”, run the smt-z3 BMC command in
  `durable/adding-a-solver-backend-touches-these-files.md` and record an `[OBS]`.
- `URA/SEAHORN_BITWUZLA_COURSE_NOTES.md` and its PDF are secondary sources
  (2026-10-01, `839a3d57`). Check the code before recording facts.
- `papers/` holds primary references. `results/` contains campaign tables.
  `bench/` snapshots `URA/scratch/bench_*.py` and `run_bench.sh` plus
  `setup.sh`. See the two READMEs for interpretation and reproduction.
- `scratch/`, `BITWUZLA_SEAHORN_PLAN.md` and `OPEN_PROBLEMS.md` are copies
  (2026-12-21) of the files in `URA/`, which stay the working versions.

## Code map

- `URA/seahorn/` branch `bitwuzla-support` started at `dev18` `839a3d57`.
  Push to `origin` (`MidVC/seahorn`) when requested. Pull `dev18` from
  the read-only `upstream` (`seahorn/seahorn`).
- `include/seahorn/Expr/Smt/` contains `Solver.hh`, `Model.hh` and
  `Z3SolverImpl.hh`. `lib/seahorn/Smt/` contains `Yices2SolverImpl.cc`,
  `MarshalYices.cc`, `MarshalBitwuzla.cc` and `BitwuzlaSolverImpl.cc`.
- See `lib/seahorn/SolverBmc.cc` and `lib/seahorn/BmcPass.cc` for the
  engine and selection, `units/units_bitwuzla.cpp` for tests and the
  `CMakeLists.txt` files at the root, in `lib/seahorn/Smt/` and in `units/`.

## Build and verification

- Use `$SEAHORN_BUILDS` (default `~/builds/seahorn`) outside OneDrive.
  Before 2026-11-08, `build/` meant the now deleted `URA/seahorn/build`.
  Both main and Clam builds need the main `CMAKE_CXX_FLAGS` from
  `journal/2026-10/2026-10-14-build-configurations.md`. Neither has Yices.
- Under `URA/scratch/`, `build_seahorn.sh` makes `build/` with Clam off and
  Bitwuzla on. `build_seahorn_clam.sh` makes `build-clam/` with Clam on
  and Bitwuzla off for Path BMC and `test/bmc`. `coverage_bitwuzla.sh`
  instruments `build-cov/`. `run_sanitizers.sh` uses `build-ubsan/`.
- LLVM/Clang 18.1.8 and shared Bitwuzla 0.9.1 in `$HOME/opt/bitwuzla-0.9.1`.
  See `journal/2026-10/2026-10-14-bitwuzla-build-and-link.md`.
  `WITH_BITWUZLA=AUTO|ON|OFF` defaults to AUTO. `-DBITWUZLA_HOME` pins
  and requires a prefix. `seahorn --version` reports the linked version.
- IntelliSense reads `build/compile_commands.json`. Keep the workspace
  settings that prevent CMake Tools presets from resetting the cache.
  OneDrive changes modes and disrupts Ninja logs. Use `git -c core.fileMode=false`
  including for staging, write lit and fuzz logs to `$TMPDIR` and retry
  Ninja on “Operation timed out”.
- See `URA/CLAUDE.md` and `2026-12-18-phase-3-verification.md` for the rules,
  agreed scope and command. Quote the `scratch/verify_all.sh` summary with
  the revision. `scratch/mutate_bitwuzla.py` and `MUTATE_MODE=lit` describe
  historical tests. The combined revision used no new source mutations.
- `units_bitwuzla` runs differential tests (`BITWUZLA_FUZZ_N`,
  `BITWUZLA_FUZZ_SEED`). `--horn-bw-check-encoding=FILE` checks translations
  against Z3. In `scratch/`, `compare_answers.py` compares per-test verdicts,
  `check_traces.py` runs sat harnesses natively and `run_cex_suite.py` runs
  `test/cex` with both solvers.
- For incremental BMC use `scratch/run_inc.sh` and `check_inc.py` for hand
  cases, `check_inc_bounds.py` for exhaustive small systems in both modes,
  and `random_loops.py` for generated programs with alternating modes.
