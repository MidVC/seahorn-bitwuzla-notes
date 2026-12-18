# Sessions

## 2026-10-02
**Theme:** Install better-than-fish and bootstrap notes for the SeaHorn/Bitwuzla project.
**Key outputs:**
- Skill symlinked: `~/.claude/skills/better-than-fish` → the clone in `URA/better-than-fish`
- `URA/CLAUDE.md` (pointer to the notes) and `research-notes/CLAUDE.md`
- `durable/adding-a-solver-backend-touches-these-files.md`
- `durable/generic-solver-interface-contract.md`
- `journal/2026-10/2026-10-02-bootstrap-and-z3-baseline.md` (smt-z3 baseline reproduced: unsat)
- `loose-ends/parked.md` (3 entries)
**Critical corrections:** none
**Status:** complete
**Next-session pickup candidates:** Build Bitwuzla locally (parked, ~half-day).

## 2026-10-14
**Theme:** Write the Bitwuzla integration plan; finish Phase 0: 0.1 (Bitwuzla build), 0.2 (lit baselines), 0.3 (build configurations); then 1.1 (build integration) on the new branch `bitwuzla-support`.
**Key outputs:**
- `URA/BITWUZLA_SEAHORN_PLAN.md` (phases 0–4; Phase 0 and 1.1 marked done)
- SeaHorn branch `bitwuzla-support` (from `dev18` @ `839a3d57`; commit `ce226670`, pushed 2026-10-15 to the fork `MidVC/seahorn`): `cmake/FindBitwuzla.cmake`, the `BITWUZLA_HOME` block in `CMakeLists.txt`, the `SeaSmt` link, and a `seahorn --version` line. `seahorn/build` now has Bitwuzla on.
- `journal/2026-10/2026-10-14-bitwuzla-build-integration.md` (1.1: opt-in design; acceptance; opsem/opsem2 unchanged from 0.2)
- `URA/scratch/test_find_bitwuzla_1.1.sh` (7 configure-only detection cases); `run_baseline_0.2.sh` now takes `OUT=`
- `journal/2026-10/2026-10-14-build-configurations.md` (0.3: `seahorn/build-clam` with Clam; test/bmc 20/20 under default and smt-z3; Yices 2.7.0 incompatible, deferred)
- `URA/scratch/build_seahorn_clam.sh`, `URA/scratch/run_bmc_baseline_0.3.sh`
- `durable/adding-a-solver-backend-touches-these-files.md`: Yices 2.7 / FindYices2 auto-detect facts; timeout-cast guard
- `journal/2026-10/2026-10-14-bitwuzla-build-and-link.md` (0.1)
- `journal/2026-10/2026-10-14-lit-baselines.md` (0.2: smt-z3 = z3direct on opsem 125+1 XFAIL, opsem2 50/50)
- `URA/scratch/run_baseline_0.2.sh` (reusable for smt-bw; checks that the flag reached the commands)
- `loose-ends/parked.md`: new entry for the upstream lit opsem_opts fix
**Critical corrections:** My first smt-z3 baseline was invalid because zsh did not word-split the `-D` parameter, so the "identical results" were two default runs. Caught by counting the flag in the executed commands. Also, plan 2.2 wrongly claimed an undefined-behavior cast when Yices is selected; the cast is guarded (fixed).
**Status:** complete
**Next-session pickup candidates:** Plan 1.2 (smt-bw selector with a stub adapter). Also still unrecorded: the overflow-predicate and BREDAND-width findings from the plan.

## 2026-10-15
**Theme:** Commit and push 1.1 to a fork; write a progress update for the professor; plan step 1.2 (solver selectors).
**Key outputs:**
- Fork `MidVC/seahorn` (`origin`; `upstream` = `seahorn/seahorn`). Commit `ce226670` (1.1) is pushed on `bitwuzla-support`.
- Progress page for the professor: https://claude.ai/artifact/DeZaDQKYPc5FWHVstG9NAy (private until shared), plus a Slack text version
- 1.2 on `bitwuzla-support` (commit `406c728e`, pushed): `SolverKind::BITWUZLA`, `--horn-bmc-solver=smt-bw`, a `SolverBmc` branch, and Path BMC `--horn-bmc-smt-solver=bw`. Every Bitwuzla route exits non-zero with a clear message until 1.4 and 2.4.
- `journal/2026-10/2026-10-15-smt-bw-selector.md`
- `URA/scratch/test_selector_1.2.sh` (5 checks on `build`, 8 on `build-clam`); `run_bmc_baseline_0.3.sh` now takes `OUT=`
**Critical corrections:** The selector test first skipped Path BMC on `build-clam`: under `pipefail`, `seahorn --help-hidden | grep -q` fails from SIGPIPE. It was caught because the printed `clam=no` was wrong for that tree.
**Status:** complete
**Next-session pickup candidates:** Plan 1.3 (`MarshalBitwuzla` encoder), which is the first real Bitwuzla code. Still unrecorded from the plan: the overflow-predicate and BREDAND-width findings.

## 2026-10-21
**Theme:** Fix the CI `opsem_opts` bug in a separate branch, at the professor's request.
**Key outputs:**
- Branch `fix-ci-opsem-opts` from `dev18` @ `839a3d57` (upstream unchanged), pushed to `MidVC/seahorn`: `690e462a` (the CI key in 4 files) and `cc65c4f6` (opsem2 forwarding). The user opens the PR to `seahorn/seahorn` `dev18`.
- `journal/2026-10/2026-10-21-ci-opsem-opts-fix.md`; `URA/scratch/verify_ci_opsem_opts.sh`
- Plan 4.3: the two fix items are marked ✅. The parked entry is marked resumed and fixed.
- PR #601 (base changed to `dev18` by the user): I wrote its description
  (problem, changes, local verification table, notes). The title is still
  "Fix ci opsem opts", which is not in conventional-commit form.
**Critical corrections:** none
**Status:** complete (waiting on the PR review)
**Next-session pickup candidates:** Plan 1.3 (`MarshalBitwuzla` encoder) on `bitwuzla-support`. Also still unrecorded: the overflow-predicate and BREDAND-width findings.

## 2026-10-22
**Theme:** Explain `FindBitwuzla.cmake`, compare ten smart-detection methods with it, and implement the recommended set (a revision of 1.1). Then plan 1.3, the encoder.
**Key outputs:**
- Smart detection, committed as `fa82ad3e` and pushed to `MidVC/seahorn`:
  - `cmake/FindBitwuzla.cmake`: search order `Bitwuzla_ROOT`, then `CMAKE_PREFIX_PATH`, then pkg-config's libdir, then the system prefixes; header from the library's own prefix; link test; searches again on every configure.
  - `CMakeLists.txt:177-214`: `WITH_BITWUZLA=AUTO|ON|OFF`; `BITWUZLA_HOME` (CMake setting or environment variable) is strict and makes Bitwuzla required.
- `scratch/test_find_bitwuzla_1.1.sh`: 25 cases, all passing (`scratch/acceptance-1.1/find-bitwuzla-smart.log`). `build/` is on and passes the selector checks 5/5; `build-clam/` is off and passes 8/8.
- `journal/2026-10/2026-10-22-bitwuzla-smart-detection.md`. The opt-in claims in the 1.1 journal, the durable note and plan 1.1 are marked superseded.
- Durable: two find-module facts (how `find_package_handle_standard_args` treats a missing version, and how `check_cxx_source_compiles` caches its result).
- Plan: a 1.1 revision note and new Linux checks in 4.3. Parked: test against a real Homebrew Bitwuzla.
**Critical corrections:** none. The opt-in decision was reversed at the user's request, not because it was wrong.
- Plan 1.3 ✅, committed as `0efbdadc` and pushed:
  - `marshal_bitwuzla` (`include/seahorn/Expr/Smt/MarshalBitwuzla.hh`, `lib/seahorn/Smt/MarshalBitwuzla.cc`, built with `-fexceptions`);
  - `units/units_bitwuzla.cpp` (target `test_bitwuzla`): 12/12 test cases, 2139 assertions, including bit-vector operators against Z3 and the overflow predicates against Z3 and exact arithmetic.
  - Three deliberate encoder bugs were each caught by the tests.
- `journal/2026-10/2026-10-22-bitwuzla-encoder.md`, which includes a probe of what Bitwuzla 0.9.1 accepts:
  - `ITE` over lambdas aborts the process;
  - equality over functions gives `unknown`;
  - nested lambdas are merged;
  - unbound variables are silently accepted.
- Plan: 1.3 ✅; notes for 1.4 (catch exceptions) and 1.7 (pointwise equality may be slow); a new risk row. Durable: two facts (`-fexceptions`; the doctest `TRUE` macro).
- Plan 1.4 ✅, committed as `22c723b5` and pushed:
  - `bitwuzla_solver_impl` and a minimal `bitwuzla_model_impl` (`BitwuzlaSolverImpl.{hh,cc}`, `BitwuzlaModelImpl.{hh,cc}`), wired into `SolverBmc`. `smt-bw` now solves with Bitwuzla.
  - Because `SolverBmc` ignores what `add()` returns, a failed `add` makes every later check `unknown`.
  - `units_bitwuzla` 17/17; selector checks 6/6 and 8/8.
  - Preview of the suites: opsem 123 + 1 expected failure + 2 `unknown` (`calloc`, constant-array equality); opsem2 50/50.
- `journal/2026-10/2026-10-22-bitwuzla-solver-adapter.md`. Durable contract note: the fact about `add()`.
**Critical corrections:** none. One error of my own: the first preview run used a relative `OUT`, so lit found no opsem2 tests. It was rerun with an absolute path.
**Status:** complete
**Next-session pickup candidates:** Plan 1.5 (array and function values, the sign convention), or the `calloc` constant-array idea for 1.7.


## 2026-10-23
**Theme:** Explain 1.3/1.4, the next steps, Phase 2 and BMC vs SMT in short answers. Then write a PDF guide to SeaHorn's representations.
**Key outputs:**
- `URA/SEAHORN_REPRESENTATIONS.pdf` (source `.tex` next to it, built with XeLaTeX). It follows three examples (`inc.c`, `mem.c`, `loop.c`) through LLVM IR, the cut-point graph, `Expr`, the BMC formula, memory arrays and lambdas, Horn clauses with Spacer invariants, the solver interface, and traces. Every listing comes from a run on `bitwuzla-support` @ `22c723b5`.
- [OBS 2026-10-23] Things seen while making the examples:
  - The `int` version of `inc.c` is proved safe: `add nsw` lets the optimizer drop the overflow.
  - With `-m64` and the default word size, `mem.c`'s formula is 48 KB; with `-m32 --horn-bv2-word-size=4` it is 1.4 KB.
  - Z3 decodes the memory array in the trace (`store(... const-array ...)`), while the Bitwuzla model prints the symbolic `store` chain (plan 1.5).
  - In the `inc.c` trace, Z3 prints `-1:bv(32)` and Bitwuzla prints `0xffffffff:bv(32)`.
**Critical corrections:** none
**Status:** complete
**Next-session pickup candidates:** Plan 1.5.

## 2026-10-29
**Theme:** Revert the encoder and adapter, rewrite Phase 1 of the plan to start from a smallest working example, then do plan 1.3.
**Key outputs:**
- `bitwuzla-support`: `654c3098` reverts the adapter (`22c723b5`), `7db2c77b` reverts the encoder (`0efbdadc`); pushed. The adapter depends on the encoder, so the user chose to revert both. The tree equals `fa82ad3e`; `smt-bw` again stops with "not implemented yet". Build OK; selector script 6/6 (its `smt-bw` case changed back).
- `URA/BITWUZLA_SEAHORN_PLAN.md`: Phase 1 rewritten as 1.3 smallest working example (Bool + common BV, `add`/`check`/`reset`), then 1.4 all BV ops, 1.5 models and traces, 1.6 arrays, 1.7 lambdas, 1.8 push/pop/assumptions/cores/SMT-LIB, 1.9 regressions, 1.10 differential checks. Lessons from the first attempt sit in each step. Phases 0, 1.1, 1.2 and 2-4 kept, with cross-references updated. Old plan: `URA/scratch/BITWUZLA_SEAHORN_PLAN.before-2026-10-29.md`.
- `URA/scratch/mwe/`: `inc.c` (sat), `inc_safe.c` (unsat), `branch.c` (sat), checked with `smt-z3`.
- `journal/2026-10/2026-10-29-revert-encoder-and-adapter.md`, with [OBS] on the operators the examples need and [FACT] on which `Solver` methods mono BMC calls. The 1.3/1.4 journals and two durable notes now say the code was reverted.
- Plan 1.3 ✅, committed as `959ea729` and pushed: a minimal `marshal_bitwuzla` (Bool + common BV ops) and `bitwuzla_solver_impl` (`add`/`check`/`reset`; the other methods exit with an error), wired into `smt-bw`. The four examples match `smt-z3`; `units_bitwuzla` 9/9; selector 6/6 and 8/8.
- First progress number: opsem 48 + 1 expected failure (77 `unknown`), opsem2 16/50 (34 `unknown`). All 111 failures rerun: every one is `unknown`, no wrong answers. Blockers: `select` 44, then 1.4's bit-vector operators. Results in `URA/scratch/progress-1.3/`; new scripts `scratch/rerun_lit_tests.py`, `scratch/compare_lit_xml.py`.
- [OBS 2026-10-29] Printing a whole Expr in an error message hung two memset tests (tree printing of a shared DAG is exponential). Fixed and unit-tested.
- `journal/2026-10/2026-10-29-step-1.3-smallest-working-example.md`.
- These notes are now a public git repo: https://github.com/MidVC/seahorn-bitwuzla-notes (`main`), with a `README.md` for readers.
**Critical corrections:** none. The revert is a change of approach, not a wrong claim.
**Status:** complete
**Next-session pickup candidates:** plan 1.4 (all bit-vector operators), probably followed closely by 1.6 (arrays).

## 2026-10-30
**Theme:** Plan 1.4: every bit-vector operator, after restoring the main build tree.
**Key outputs:**
- Plan 1.4 ✅, committed as `615ef6fd` and pushed. `marshal_bitwuzla` encodes every `BvOpKind`, including the nine overflow predicates (Z3's one-direction meaning, built from Bitwuzla's two-direction tests plus the sign). It rejects `INT2BV`/`BV2INT` and `BEXT_ROTATE_*` on purpose.
- `units_bitwuzla` 12/12 (2332 assertions): every operator against Z3 on all 3-bit inputs, the overflow predicates against Z3 and exact arithmetic at widths 1-4. Four planted bugs were all caught.
- Examples `scratch/mwe/{divshift,divshift_safe,overflow,overflow_safe}.c` match `smt-z3`, as do the 1.3 ones; `mem.c` added as `Pending: 1.6`. New runner: `scratch/run_mwe.sh`.
- Progress number: opsem 86 + 1 expected failure (was 48 + 1), opsem2 21/50 (was 16). No 1.3 pass lost; all 68 failures answer `unknown`. Blockers now only `select` 64, `const` 2 (1.6) and lambda `fapp` 2 (1.7). Results in `URA/scratch/progress-1.4/`.
- [FACT] `sea` lowers the overflow intrinsics unless given `--with-arith-overflow`; Z3's marshal silently drops a third argument of `bvsub`, `bvmul`, the divisions and the shifts.
- [OBS 2026-10-30] VS Code's CMake Tools had left `seahorn/build` without `CMakeCache.txt`; reconfigured with the original values (command now recorded in the journal). It happened again at 11:36: CMake Tools used upstream's `Debug-jammy` preset, whose build folder is `seahorn/build`. Fixed in `URA/.vscode/settings.json`; IntelliSense now reads `build/compile_commands.json`.
- `journal/2026-10/2026-10-30-step-1.4-bit-vector-operators.md`; plan notes "From 1.4" in 1.6 and 1.7.
**Critical corrections:** none. One error of my own: restoring the encoder with `cp -p` kept its old timestamp, so ninja installed the planted bugs once; caught by the unit tests and rebuilt.
**Status:** complete
**Next-session pickup candidates:** plan 1.5 (models and traces) or 1.6 (arrays, which unblocks 64 tests).

## 2026-11-08
**Theme:** Full verification of plan steps 1.1-1.4, with fixes.
**Key outputs:**
- One commit, `4639f539`, pushed 2026-11-10 (two local commits squashed): FindBitwuzla reads the version from the library without `bitwuzla.pc`; the encoder rejects `=>`, `<=>`, `=`, `distinct` with other than two arguments; Bitwuzla's encoding errors become `UnsupportedExpr`; new tests.
- New tests: Boolean truth tables against Z3, one-argument n-ary operators, and a differential fuzzer whose `sat` answers are certified by Z3. 320000 fuzzed checks: 0 disagreements.
- Mutation test: 67 of 68 planted bugs caught; the survivor is equivalent. `scratch/mutate_bitwuzla.py`.
- opsem/opsem2 answers per test against `smt-z3`: 107 same (106 + 1 where neither answers; see 2026-11-10), 69 `unknown` (`select` 65, `const` 2, `fapp` 2), 0 different. Other checks (examples, selector 6/6 + 8/8, detection 27/27, UBSan, Guard Malloc, other unit tests) pass.
- Independent review by a subagent: no wrong-answer path; its four points were fixed or parked.
- Build trees moved out of OneDrive to `~/builds/seahorn` (`SEAHORN_BUILDS`); new `scratch/build_seahorn.sh`; scripts and VS Code settings updated; same results on the new trees; old trees (5.8 GB) deleted.
- `journal/2026-11/2026-11-08-verification-of-steps-1.1-1.4.md`; two items added to `loose-ends/parked.md`.
**Critical corrections:** none of earlier claims. The 1.4 note that bit-vector n-ary forms are only built by Z3-to-Expr converters stands; opsem's default simplifier is such a converter (parked question about `smt-z3`).
**Status:** complete
**Next-session pickup candidates:** the CI fix (see 2026-11-10); plan 1.5 or 1.6.

## 2026-11-10
**Theme:** Push the verification fixes; fix CI on the fork.
**Key outputs:**
- `b18030e8` and `50ec55b9` squashed into `4639f539` (same tree) and pushed to `bitwuzla-support`; notes updated to cite it and pushed (`a6a5a89`).
- CI on the fork failed because `MidVC` is not lowercase. Fix (lowercase the owner, fall back to seahorn's buildpack image) on its own branch `fix-ci-buildpack-image` (`7a284207`, based on upstream `dev18` @ `2e9eed07`); PR https://github.com/seahorn/seahorn/pull/614.
- `journal/2026-11/2026-11-10-ci-fork-buildpack-image.md`.
- The user chose verification rules (now in `URA/CLAUDE.md`): pass criteria first, differential testing, mutation with bugs written by a separate agent, safe failure, fresh review before pushing, a correctness case per step; plus three tools set up once.
- Formula check (translation validation), commit `1ab43e7b` (pushed): `--horn-bw-check-encoding=FILE`. On opsem/opsem2, 2485 formulas `SAME`, 0 `DIFFERENT`. It caught 11 of 14 encoder bugs planted at lit level; the 3 survivors are explained.
- `scratch/coverage_bitwuzla.sh` (93.3% of lines; every other line has a reason) and `scratch/verify_all.sh` (one table, all checks).
- Bugs planted in the check by a separate agent: all 21 caught or explained (1 equivalent), after 5 tests added for the survivors.
- A fresh review found false-`SAME` cases through constant names, and `verify_all` passing too easily. All fixed and tested.
- `journal/2026-11/2026-11-10-verification-tools.md`.
**Critical corrections:** my first CI draft (lowercase only, plus a repository variable) would still have failed without the variable: the fork has no image of its own. The 2026-11-08 "107 same" counted a test where neither solver answers: 106 + 1 (superseded there).
**Status:** complete
**Next-session pickup candidates:** after #614 merges, sync the fork's `dev18` so draft PR #1 gets CI; plan 1.5 or 1.6. Each step from now on follows the verification rules.

## 2026-11-10 (later): plan step 1.5
**Theme:** Push the verification tools; plan 1.5 (models and traces), the first step under the verification rules.
**Key outputs:**
- Pushed `1ab43e7b` (formula check) and the notes (`6ca28b8`).
- Plan 1.5 ✅, SeaHorn commit `8b85c705` (local until the user approves the push): `bitwuzla_model_impl`, a generation counter so an out-of-date model gives `nondet`, `decode_bitwuzla_value` (unsigned numerals). `--log=cex` and `--cex` work with `smt-bw`.
- Evidence: the fuzzer compares 448,032 model values with Z3 (8 seeds), all four `sat` examples' harnesses reach the error natively (`scratch/check_traces.py`, with a negative control), `test/cex` 1/5 (4 wait on memory), 25 independent mutants (24 caught, 1 equivalent), a fresh review (5 test weaknesses fixed), `verify_all` PASS.
- New scripts: `check_traces.py`, `run_cex_suite.py`; `verify_all.sh` rows `traces` and `cex`.
- `journal/2026-11/2026-11-10-step-1.5-models-and-traces.md` (criteria, results, correctness case).
**Critical corrections:** my first negative control passed when the harness had not even linked; it now requires a real run. llvm-cov counts a line after a call that threw as run, so coverage numbers can be slightly high (recorded in the journal).
**Status:** complete (pushed 2026-11-10: `8b85c705`, notes `895354e`)
**Next-session pickup candidates:** push `8b85c705` and these notes (asked first); plan 1.6 (memory as arrays; notes "From 1.5" in the plan); after #614 merges, sync the fork's `dev18`.

## 2026-11-10 (evening): plan step 1.6, and a whole review
**Theme:**
- push 1.5;
- plan 1.6 (memory as arrays) under the verification rules;
- then a fresh review of every feature that no review had seen.

**Key outputs:**
- Pushed `8b85c705` and the notes `895354e`.
- Plan 1.6 ✅, SeaHorn commit `29b09883` (local until the user approves the
  push). It encodes arrays from bit-vectors to bit-vectors. The model
  decodes array values and evaluates structs field by field, and has two
  guards against Bitwuzla 0.9.1's wrong values for array equalities.
- Results: `test/cex` 5/5 with `smt-bw` (was 1/5); opsem/opsem2 170 same
  as `smt-z3` (was 106), 0 different; formula check 2953 `SAME`, 0
  `DIFFERENT`.
- Evidence: 8 × 4000 fuzzed formulas with arrays (0 disagreements, 267,792
  model values equal Z3's), 45 independent mutants (44 caught, 1
  equivalent), a fresh review, `verify_all` PASS (152/156 mutants, the 4
  survivors known equivalent).
- The whole review (three agents: CI fix, scripts and examples, the whole
  adapter) found no wrong answer in the adapter. It found script checks
  that could pass vacuously; those are fixed (`run_mwe.sh`, `verify_all`'s
  examples, selector, detection and clam rows, `check_traces.py`). The
  rest is parked (5 entries).
- `journal/2026-11/2026-11-10-step-1.6-memory-as-arrays.md`,
  `journal/2026-11/2026-11-10-whole-review-of-unreviewed-features.md`.

**Critical corrections:**
- My first reading of Bitwuzla's wrong array-equality value (the `TODO` in
  `ArraySolver::value`, equalities outside the assertions only) was wrong.
  The evaluator compares value terms, and substitution brings asserted
  equalities in too. Found by the review; fixed with the second guard;
  superseded in the 1.6 journal.
- `check_traces.py`'s docstring said the trace does not print
  `shadow.mem.init` or memory PHIs; it prints their values.
- The examples' comments claimed operations that the optimizer removes.
- My own process slip: a hand-made mutant run in a command that timed out
  left a planted bug in the source for a few minutes; it was caught and
  restored (checked against the frozen copy), and every later build and
  check used the restored source. Only the mutation script, which
  restores on signals, touches sources now.

**Status:** complete (pushed 2026-11-13: `29b09883`, notes `75cfe1b`)
**Next-session pickup candidates:** push `29b09883` and these notes (asked
first); sync the fork's `dev18` (#614 is merged); plan 1.7 (lambdas; notes
"From 1.6" in the plan); the parked entries from the whole review.

## 2026-11-12 to 2026-11-13: plan step 1.7
**Theme:** Plan 1.7 (lambdas and binders, `--horn-bv2-lambdas`) under the
verification rules; a progress report for the professor.
**Key outputs:**
- Plan 1.7 ✅, SeaHorn commit `0a0d2691` (local until the user approves the
  push, with `29b09883` of 1.6). The encoder handles `lambda`, `forall`,
  `exists`, `fapp`, stores into functions, pointwise function equality, and
  `ite` of functions. The model gives `nondet` for functions, and for every
  term while an assertion has a quantifier.
- Results: lit with `smt-bw` opsem 123 + 1 (was 87 + 1), opsem2 50/50 (was
  47); every RUN line of opsem/opsem2 compared: 289 of 293 the same as
  `smt-z3`, 0 different; formula check 3089 `SAME`, 0 `DIFFERENT`.
- Evidence: 8 × 4000 fuzzed formulas (30.5% with lambdas, 45.3% with
  quantifiers) and 16,000 formulas against Z3 on expanded function
  equalities, 0 disagreements; 41 independent mutants (36 caught, 5
  equivalent); a fresh review (findings fixed or parked); `verify_all` PASS
  (188/197 mutants, coverage 96.16%).
- Not met, and reported: `memphi_lambda.c`'s counterexample has no values
  (a quantifier in the formula), and a wrong quantified encoding is
  `UNDECIDED`, not `DIFFERENT`.
- Scripts: `rerun_lit_tests.py` reruns every RUN line, including those lit
  skips after a failing one; `check_traces.py` knows a marked known
  limitation; `compare_answers.py` and `verify_all.sh` updated.
- `journal/2026-11/2026-11-12-step-1.7-lambdas-and-binders.md`; three
  parked entries; plan notes "From 1.7" in 1.8 and 2.2.
- `URA/PROGRESS_REPORT_2026-11-13.md` (not in this repo): what is
  implemented and the evidence that it is correct, for the professor.
**Critical corrections:**
- Bitwuzla's time limit does not bound its quantifier procedure (a check
  ran 3 hours past 5 s), and neither would a `Terminator`. The fuzz tests
  now kill a quantified check in a child process; plan 2.2 needs the same.
- `define-fun` in the formula check made Z3 5.1.0 report false
  differences; it prints top-level lets instead.
- Two of my own criteria conflicted (M2 and E2). The criteria were kept,
  and E2 is reported as not met.
- My 1.7 change to `rerun_lit_tests.py` left out RUN lines after a failing
  one, so `calloc`'s lambda lines were never compared. Found by
  `verify_all`; fixed, with a negative control.
- After a review fix, two mutants the tests had caught survived. Found by
  `verify_all`'s full mutation run; a test was added.
**Status:** complete (pushed 2026-11-13: `0a0d2691`, notes `308800f`)
**Next-session pickup candidates:** push `29b09883`, `0a0d2691` and these
notes (ask first); sync the fork's `dev18` (#614 is merged); plan 1.8 (notes
"From 1.7"); parked: models of lambda-mode memory PHIs, decoding lambda
values, the check's quadratic printing.

## 2026-11-18: plan step 1.8, and CI on the fork
**Theme:** Plan 1.8 (the rest of the solver interface: scopes, assumptions,
cores, SMT-LIB output) under the verification rules; why the fork's CI
failed.
**Key outputs:**
- Plan 1.8 ✅, SeaHorn commit `4ebc4f98` (pushed 2026-11-18).
  `push`/`pop`, `check_with_assumptions`, `unsat_core`, and a
  `to_smt_lib` that prints the adapter's own record of the assertions
  (new `BitwuzlaSmtLib.cc`: beta-reduction, renaming, shared terms defined
  once).
- Results: `-o` on every opsem/opsem2 RUN line, 293 files, read by both
  binaries, 0 different; Z3 proves all 293 equal to `smt-z3`'s formula.
- Evidence: a new fuzzer of random scripts, 8 × 2000 scripts, 108,945
  checks, 0 disagreements, 37,868 cores and 38,625 models 0 bad; Path BMC's
  MUC classes on the adapter; 58 independent mutants (55 caught, 3
  equivalent); a fresh review (2 defects fixed: exponential output,
  reserved names); `verify_all` PASS (242/255 mutants, coverage 96.66%).
- Not met, and reported: 7 `unknown`s carried over from an earlier
  const-array check (parked); the MUC's private minimisation is tested
  through a copy.
- CI: synced the fork's `dev18`; clang-format commit `4cdfa9da` (pushed).
  Commitlint left as it is; SPDX headers wait for the user.
- Scripts: `check_smtlib_output.py` (new), a `smtlib` row in
  `verify_all.sh`; `mutate_bitwuzla.py` has 255 mutants.
- `journal/2026-11/2026-11-18-step-1.8-rest-of-the-interface.md`; a parked
  entry; plan notes "From 1.8" in 2.4.
**Critical corrections:**
- Plan: constructing with `PRODUCE_UNSAT_ASSUMPTIONS` made a 1.6 formula
  `unknown` (it turns on unsat cores). It is now turned on by the first
  assumption check.
- `print_formula` prints the preprocessed formula after a check, and
  Bitwuzla's parser cannot read `lambda`: the adapter prints its own.
- My first printer could grow exponentially and missed reserved names
  (found by the review).
- The first full `verify_all` failed: a retargeted mutant no longer matched
  after clang-format, and a planted exponential printer stalled the run for
  3.5 hours because the size test kept going after a failed depth. Both
  fixed; the rerun passed in 1 h 45 min.
**Status:** complete (pushed 2026-11-18: `4ebc4f98` and these notes)
**Next-session pickup candidates:** check the fork's CI on `4ebc4f98`;
SPDX headers (user's decision); plan 1.9; parked: the `unknown`
that carries over after a const-array equality.

## 2026-11-19: plan steps 1.9 and 1.10
**Theme:** regression runs and soundness checks, extended to convince the
user (and their professor) that the backend is correct; also a progress
summary for the professor (a private Claude Doc).
**Key outputs:**
- Plan 1.9 ✅ and 1.10 ✅ on `4ebc4f98` (no adapter change needed).
  **Phase 1 ✅**: three exit criteria met; the user accepted the traces one
  in the stronger form (where the paths differ, both counterexamples reach
  the error, except the known lambda-mode case).
- New tools in `scratch/`: `random_programs.py` (random C programs, truth
  from native runs on every input), `run_more_suites.sh`,
  `bitwuzla_selfcheck.py`, `build_seahorn_ubsan.sh`, `run_sanitizers.sh`;
  `MUTATE_MODE=random`; `verify_all` rows `suites`, `selfcheck`, `random`,
  `--sanitizers`.
- Results: 4500 random programs, 0 wrong answers; 2652 counterexamples
  reach the error natively, 122 the known case; 92,240 formulas equal to
  Z3's; 395 Bitwuzla self-checks, 0 failed; 0 UBSan reports; planted bugs
  14/14 in random mode; `verify_all` PASS with every row.
- Found: a SeaHorn bug (`icmp` on `i1`, Z3 crashes, `smt-bw` answers
  `unknown`), SeaHorn front-end nondeterminism on some suites, and a wrong
  Z3 5.1.0 model on the 1.6 formula. Two parked entries.
- `journal/2026-11/2026-11-19-steps-1.9-1.10-regression-and-soundness.md`
  (with the correctness case).
**Critical corrections:**
- Two fresh reviews of the tools found real gaps before any result was
  used. The worst: the four-suite comparison compared nothing (a path bug,
  hidden because two empty answer files compare as equal), and the two
  solvers could run each other's counterexample (a shared `/tmp` path).
- A planted bug that made every answer `unknown` passed the random check:
  giving up everywhere is safe, but must fail. Now it does. Each excuse
  in the tool (known bug, known case) is now bounded.
- N2 (30% unreachable) failed on the first 2000 programs (26.7%); the
  generator was changed and the second run met it. Both reported.
**Status:** complete (notes pushed 2026-11-19)
**Next-session pickup candidates:** Phase 2 (2.1 struct sorts); the
SeaHorn `icmp i1` bug report (the user will decide later); SPDX headers
(user's decision); parked: the lambda-mode case with no values, and the
p0046 speed gap.

## 2026-11-24: the upstream PR, and Path BMC dropped
**Theme:** the professor's questions on the progress update: is there a
PR, and why is Path BMC on the list?
**Key outputs:**
- Draft PR seahorn/seahorn#618 (`MidVC:bitwuzla-support` → `dev18`), with
  a description for SeaHorn's maintainers. The fork's draft
  MidVC/seahorn#1 was closed with a pointer to it. It merges with no
  conflicts. Licensing fails (no SPDX headers yet); commitlint fails on one
  header.
- Plan 2.4 (Path BMC with Bitwuzla): **not planned**. Path BMC uses only
  the generic solver interface, which the adapter has implemented since
  1.8, so it needs no backend work. Its two problems from the 1.8 review
  are parked.
- A reply to the professor (in the conversation, for the user to send).
- Commitlint: `4639f539`'s header shortened (77 → 71 characters), so the
  last 7 commits were rebuilt with the same files, messages and authors
  (checked commit by commit) and force-pushed. Commitlint now passes. Old
  → new: `4639f539` → `9548f65d`, `1ab43e7b` → `c061f4b6`, `8b85c705` →
  `1c110ca8`, `29b09883` → `38b63935`, `0a0d2691` → `70198da4`, `4cdfa9da`
  → `10f7f446`, `4ebc4f98` → `2f78f904`. The old hashes, cited in the
  notes up to 2026-11-19, stay reachable through the tag
  `bitwuzla-support-before-reword` on the fork.
- **CI runs the Bitwuzla tests** (the user's request): a new job,
  `bitwuzla`, builds Z3 5.1.0 and Bitwuzla 0.9.1 (with GMP 6.3.0, MPFR
  4.2.1), runs `units_bitwuzla` (49/49) and opsem/opsem2 with `smt-bw`
  (127 + 1 expected failure, calloc left out; 50/50). The `test` job is
  unchanged. A planted encoder bug turned the job red. Commits on the PR
  branch: a merge of upstream `dev18` (`09eee7f6`), `341ec455` (portable
  random formulas), `ed40fa9f` (CI). Journal:
  `journal/2026-11/2026-11-24-ci-runs-bitwuzla-tests.md`.
- Found on the way: CI's Z3 4.8.9 gets `bvsmul_no_overflow` wrong at small
  widths (135 cases) and cannot parse the SMT-LIB overflow predicates; the
  unit tests' generator drew different formulas on Linux and macOS (fixed);
  upstream's new `bmc` tests broke two of my local tool rows (fixed).
- The full `verify_all` on `ed40fa9f` failed one row: a planted bug that
  only the random scripts had caught survived once the generator fix
  changed the scripts. A fixed check in `scopes restore the model guards`
  now catches it; rerun: **VERIFY ALL: PASS**, mutation 242/255 with 0
  unexplained. The test change is not committed yet. Four more planted
  bugs caught only by random tests are parked.
**Critical corrections:**
- My first CI check of the solver option could not fail (lit.cfg prints the
  option before any test), and a hung test would have passed as "Skipped".
  Both found by the fresh review, both fixed and tried on doctored logs.
- I first wrote that all 6 CI unit failures came from Z3 4.8.9; only two
  causes were checked, and one failure was the generator's, in our test.
**Status:** complete; notes not pushed yet.
**Next-session pickup candidates:** #618's CI results; SPDX headers (the
user's or the professor's decision); whether the `bitwuzla` CI job should
move to an Ubuntu 24.04 image (the toolchain PPA floats: libstdc++6 is a
GCC 16 snapshot); Phase 2 (2.1 struct sorts); the SeaHorn `icmp i1` bug
report (later).

## 2026-11-26: n-ary bvmul bug filed upstream (#622)
**Theme:** check OPEN_PROBLEMS.md B1 (Z3 encoder keeps two arguments of
n-ary operators) against upstream issues; file it.
**Key outputs:**
- No earlier issue matched. Filed
  https://github.com/seahorn/seahorn/issues/622 with C reproducers.
- Reproduced: under `--horn-bv2-simplify` (set in `vcc.yaml`), `x*y*z` and
  `x^y^z` lose their third argument inside opsem's simplifier, so safe
  programs answer `sat` with `z3`, `smt-z3` and `smt-bw`. Journal:
  `journal/2026-11/2026-11-26-nary-bvmul-dropped-by-simplifier.md`.
- Updated the parked entry and `URA/OPEN_PROBLEMS.md` B1.
**Critical corrections:**
- Step 1.4's reading ("opsem never builds these n-ary, or `smt-z3` would be
  wrong") and the parked entry ("Bitwuzla would be right; a formula-check
  `DIFFERENT` would show it") were wrong. The drop happens before any
  solver sees the formula, so the formula check cannot catch it.
**Status:** complete; notes not committed.
**Next-session pickup candidates:** maintainers' answer on #622; the fix
and a lit test; whether the default `simplify-nonmem` paths can trigger it.

## 2026-11-26 to 2026-12-01: plan 2.1, 2.2 and 2.3 done
**Theme:** struct memory models with `smt-bw` (2.1), a time limit for every
solver (2.2), and a choice of solver for the vacuity checks (2.3).
**Key outputs:**
- 2.1: no encoder change was needed; a `memmodels` row in `verify_all`
  (four struct sets, 8 negative controls), `MEM_OPT` in `check_traces.py`,
  the unit test `bitwuzla.struct terms are refused`, the reproducer
  `scratch/memmodels/vec2.ll`. Journal
  `journal/2026-11/2026-11-26-step-2.1-struct-memory-models.md`, with its
  correctness case.
- 2.2: `Solver::set_timeout`, Z3's `:timeout`, a deadline terminator and a
  forked child for quantified Bitwuzla checks,
  `--horn-bmc-solver-timeout=SEC`; `check_timeout.py` and the `timeout`
  row. Journal `journal/2026-11/2026-11-26-step-2.2-time-limit.md`, with
  its correctness case.
- SeaHorn commits `568caff4` (2.1), `d9de616c` (2.2), `86a52d07` (a test
  that kills the time-limit child mid-check), local, not pushed.
- Final `verify_all` on `86a52d07`: **VERIFY ALL: PASS**, planted bugs 284
  of 302 caught, 0 unexplained.
- 2.3: design, pass criteria, an early review of the patch and 22 planted
  bugs, all before any build; then `--horn-bv2-vacuity-solver=z3|smt-z3|smt-bw`
  (default `z3`), the `vacuity` row (`check_vacuity.py`, `run_vacuity.sh`,
  hand inputs in `scratch/vacuity/`, a vacuity mode in
  `random_programs.py`), a vacuity pass in `mutate_bitwuzla.py`. Journal
  `journal/2026-11/2026-11-27-step-2.3-vacuity-solver.md`, with its
  correctness case. SeaHorn commit `d620c4ba`, local, not pushed.
- Final `verify_all` on `d620c4ba`: **VERIFY ALL: PASS**, planted bugs 301
  of 324 caught, 0 unexplained.
- A Z3 5.1.0 bug: after a check cancelled by `:timeout`, the next sat
  check can return a wrong model (the answer stays right). Reproduced
  without SeaHorn; it fails the ground-check time-limit unit test about 4
  times in 30 under heavy load. In the 2.2 journal and `parked.md`.
**Critical corrections:**
- The plan's 2.1 premise ("Z3 and Yices have native tuples"; flatten
  structs) was wrong: SeaHorn's Z3 encoder has no struct case. Then my own
  "no struct ever reaches a solver" was wrong too: the review found
  `vec2.ll` (vector operations on pointers), where `smt-z3` crashes and
  `smt-bw` answers `unknown`.
- tracking-mem alone is the default memory manager; the row now runs it
  with extra-widemem.
- A DIFFERENT under tracking-mem was not a loaded machine but the 2.2
  reviewer killing my `seahorn` processes.
- A planted bug counted as caught (*dead child counts as finished*) was
  caught only by winning a race; another (*fresh name clashes*) was
  counted as caught by a test that never runs its code, probably because
  of load. Lesson: check which test failed and whether it can change its
  mind.
- My 2.3 change to `coverage_bitwuzla.sh` reported 926 lines not run on a
  commit where `BvOpSem2.cc` had no changed line; fixed.
- The plan's 2.3 premise (incremental mode needs push/pop or assumptions)
  was wrong: nothing is ever taken back.
- Z3's own vacuity check gives up in lambda mode (`QF_ABV` refuses
  lambdas).
- A background run dies with the Claude session that starts it; long
  runs now start in a process session of their own.
- 2.3's U3 premise was wrong: the opsem tests only *declare*
  `__VERIFIER_assert`, so opsem gives 0 report lines. My first count
  included the declarations.
- 2.3's random oracle assumed one assertion site; `-O3` can split it into
  several. Judged per program by a rule written after the run (U4 not met
  as written).
- The first 2.3 mutation run was not a result: quick mode had never run,
  and `abspath` vs lit's real path (`/var` -> `/private/var`) made every
  planted bug look "caught". Fixed, and the mutation script now checks
  the unplanted build first.
- `verify_all`'s vacuity row would have failed on a missing `clam.log`,
  and the coverage script skipped the default `z3` solver's dump; both
  fixed before the final run.
- A unit-test failure under load was not our bug but Z3's (above).
**Status:** 2.1, 2.2 and 2.3 complete.
**Next-session pickup candidates:** the unit-test change for the Z3 bug
(the user's call); push the four commits to #618 (the user's call);
report the Z3 bug upstream (the user's call); V1 (a hard time bound for
every check, parked); the `vec2.ll` SeaHorn bug (parked); Bitwuzla
0.10/0.11; 2.5.

## 2026-12-01: #618 pushed, upstream's #622 fix merged, plan 3.1 done
**Theme:** the 2.1 to 2.3 commits pushed to #618; the CI failure that
upstream's fix of our bug report caused; Bitwuzla's engine options from
SeaHorn's command line (3.1).
**Key outputs:**
- `d620c4ba` pushed to #618 and the PR description updated; these notes
  pushed (`67a8aa5`). The Z3 cancel-model bug is OPEN_PROBLEMS E2 (the
  user will deal with it).
- Upstream `dev18` merged (`975486fc`) and the unit test changed to expect
  SAME for three-factor `bvmul` and `bvxor` (`0547b859`); `verify_all
  --clam` PASS. Journal
  `journal/2026-12/2026-12-01-upstream-622-fix-merged.md`.
- 3.1: `--horn-bw-opt=NAME=VALUE` (checked when the command line is
  parsed, applied to every Bitwuzla instance), `--log=bw.opts`; the fuzzers
  under six configurations; the `options` row (`run_options.sh`,
  `check_options.py`, 15 controls); `MUTATE_MODE=options` with 37 planted
  bugs; `scratch/mwe/options.c` and `options_safe.c`. Journal
  `journal/2026-12/2026-12-01-step-3.1-engine-options.md`, with its
  correctness case. SeaHorn commit `8e83574b`.
- `975486fc`, `0547b859` and `8e83574b` pushed to #618 (to fix its CI and
  add the option); the PR description updated. The problems found are in
  OPEN_PROBLEMS (A3 to A5, B4, Bitwuzla F1 to F4); the user will deal with
  them.
- Final `verify_all` on `8e83574b`: **VERIFY ALL: PASS**, planted bugs 338
  of 361 caught (37 of 37 options), 0 unexplained.
- OPEN_PROBLEMS B4: a mistyped `--horn-...` option prints the help and
  exits 0 (LLVM's `-h` alias).
**Critical corrections:**
- I updated `MEETING_2026-11-27.md` after its meeting; the user said
  meeting files are frozen once the meeting is over. Restored.
- #618's CI failed after the push. Not our code: CI tests the PR merged
  with `dev18`, which had gained upstream's fix of our report #622, and our
  test recorded the old Z3 encoding.
- My 3.1 design said a bad option in `build-clam` exits 1 with "Unknown
  command line argument". It prints the help and exits 0, from LLVM's `-h`
  alias. Recorded as not met as written, not redefined.
- The options checker's controls counted as caught on any problem, and
  the real `build-clam` problem was in every doctored copy, so 12 of 13
  proved nothing. A control must now add a problem of its own.
- The script fuzzer's checks of which paths the generator takes came over
  to the engine-option runs by mistake (they failed under local search);
  under options the fuzzers now check answers, models and cores only.
- The planted bugs found two test gaps (an empty numeric value, the order
  of the refusal and the long-name check); closed, then caught.
- The early review: a check that throws left Bitwuzla's assumptions
  asserted, so the next check could answer a wrong `unsat` (now every
  check is `unknown` until `reset()`); local search with no limit never
  ends (now a warning); other SAT solvers would throw into SeaHorn (now
  `sat-solver` is `cadical` only).
- I first counted 13 refused options; the list has 14. Corrected before
  any test was written.
**Status:** 3.1 complete.
**Next-session pickup candidates:** #618's CI on `8e83574b`; the problems
in OPEN_PROBLEMS (the user's call); 3.2 (local search), started next.

## 2026-12-01 to 2026-12-02: plan 3.2 done (local search)
**Theme:** Bitwuzla's local search from SeaHorn: a budget for local search
alone, and the evidence that its `unknown` is never reported as safe.
**Key outputs:**
- No new solver name: 3.1's `--horn-bw-opt` chooses `bv-solver=prop` (bug
  finding only) or `preprop` (Bitwuzla's own sequential portfolio). New:
  `bv-solver=prop` gets preprop's budget for each of `prop-nprops` and
  `prop-nupdates` not set, so a check it cannot decide ends `unknown`
  instead of never ending; a time limit does not lift it. SeaHorn commit
  `95567415` (local, not pushed).
- The fuzzers under two new configurations (G, H); the `localsearch` row
  (`run_localsearch.sh`, `check_localsearch.py`, 20 controls);
  `MUTATE_MODE=localsearch` with 20 planted bugs; `BW_OPTS` and
  `UNKNOWN_OK` in `check_traces.py` and `random_programs.py`;
  `scratch/localsearch/prime_safe*.c` and `scratch/mwe/localsearch.c`.
- Journal `journal/2026-12/2026-12-01-step-3.2-local-search.md`, with its
  correctness case. Final `verify_all` on `95567415`: **VERIFY ALL: PASS**,
  planted bugs 358 of 381 caught (20 of 20 local search), 0 unexplained.
- Under `prop`, opsem/opsem2: 0 answers different from Z3, 122 of 126 bugs
  found; 300 random programs: 0 wrong, 110 of 166 bugs found.
- 3.1 journal: #618's CI on `8e83574b` failed on the Z3 bug E2 (not
  rerun; the user will deal with it).
**Critical corrections:**
- My first budget rule (none if either limit is set) left `prop` with one
  limit 0 unlimited; the early review showed preprop sets each limit
  separately, and the rule now does too. Its other finding, that a time
  limit does not lift the budget, was kept as a design choice and
  documented.
- My first example bug was not found by local search even with no limit,
  and the hand runs passed `--cex` without `--log=cex`, so the "no harness
  after unknown" check could not fail. Both fixed.
- `sea` keeps only its last `--log`, so adding `--log=bw.opts` dropped
  every harness in the first run. The tools now join the logs with `:`.
- My checker was wrong in four places (P's command count, a "local search
  ran" check that the default's answers also passed, front-end-discharged
  programs, two controls that did not match the files); the negative
  controls found them.
- L5 not met as written: 4.99 s of CPU time against the 5.0 s I wrote. The
  check now uses the timeout row's 4.8 s; recorded as a change after the
  run.
- The fresh review: the `random` and `traces` parts could not fail if
  local search found nothing or never ended, and the hand runs had no
  wall-clock limit. Fixed, with new controls.
- The planted bugs' three survivors were test gaps (a time limit set
  before the instance is built; the help text); closed, then caught.
**Status:** 3.2 complete. A review probe left a `seahorn` process running,
which the agent could not kill; left to the user.
**Next-session pickup candidates:** pushing `95567415` to #618 (the
user's call); the parallel portfolio (the user's call; 4.2 measures
first); the problems in OPEN_PROBLEMS.

## 2026-12-02 to 2026-12-07: plan 4.1 done (benchmarks)
**Theme:** the first benchmark campaign: Bitwuzla against Z3 on SV-COMP
tasks, with every answer checked and every run accounted for.
**Key outputs:**
- Scripts `scratch/bench_manifest.py` (the fixed set: SV-COMP 2026
  BitVectors 49, Arrays 440, AWS 353, and p0046 = 843 tasks, with hashes),
  `bench_run.py` (compile, front end, three solvers; 120 s and 12 GB per
  run), `bench_check.py` (classes, invariants, explanations, answers across
  runs), `bench_controls.py` (59 controls); `verify_all`'s `bench` row;
  `MUTATE_MODE=bench` with 24 planted bugs by a separate agent.
- Results in `$SEAHORN_BUILDS/results/bench-2026-12-02-95567415/`.
  Solved: `smt-bw` 684, Z3 659 (AWS 315 vs 288, Arrays 330 vs 331,
  BitVectors 39 each, p0046 0 vs 1). 0 tasks with both `sat` and `unsat`
  (3076 definite answers); formula check 2,036,247 SAME, 0 DIFFERENT; 262
  of 262 `sat` models checked; the 43 `sat` answers on safe tasks
  explained as SeaHorn's model of the program.
- Nine SeaHorn problems recorded (OPEN_PROBLEMS B5 to B13; B9, a dead
  `br i1 undef` that drops most of the program, is serious), and D2 (the
  memory guard depends on macOS's compression).
- Journal `journal/2026-12/2026-12-02-step-4.1-benchmarks.md`, with its
  correctness case. Final `verify_all` on `95567415` (2026-12-06 23:16 to
  2026-12-07 13:37): **VERIFY ALL: PASS**, planted bugs 382 of 405 caught
  (bench 24 of 24), 0 unexplained.
- `URA/PROGRESS_SINCE_MEETING_2026-11-27.md`: a summary of everything since
  the last meeting, for the user's review.
- `results/` (new): the campaign's tables (manifest, run tables, classes,
  settings, machine load, the checker's outputs regenerated on 2026-12-07)
  and the final `verify_all` table; logs, formulas and task copies stay
  local (465 MB).
**Critical corrections:**
- I first counted 861 tasks; it is 843 (fixed before the manifest was
  built).
- I compiled the tasks for this Mac instead of SV-COMP's platform; the
  fresh review found it. I had also blamed SeaHorn for a Mac-only asm
  problem.
- I overstated three explanations ("each change alone", "8 tasks", really
  7, and "crash the same way").
- The first planted-bug run caught 16 of 24: the 8 survivors were test
  gaps, and `mutate_bitwuzla.py` stopped early on a manifest bug that left
  the manifest unchanged. 11 controls added and the harness fixed; 8 of 8
  then caught.
- I started the first final `verify_all` with `nohup` only; it died with
  the Claude session after 75 of 405 planted bugs. Rerun in a process
  session of its own (Python `Popen(start_new_session=True)`).
- B8 (repeatability) and B13's clause that the other rows' numbers stay as
  in 3.2's run were not met as written; both recorded, not redefined
  (OPEN_PROBLEMS G6).
**Status:** 4.1 complete. On 2026-12-07, at the user's request,
`95567415` was pushed to #618 (its description updated for the local
search budget), and the notes and `results/` committed and pushed.
**Next-session pickup candidates:** 4.2 (longer limits on the unsolved
tasks, PAR-2, Bitwuzla's options, the `array-fpi` lead); the user's
decisions G4 to G6; the problems in OPEN_PROBLEMS.

## 2026-12-07 to 2026-12-16: the benchmark scripts published
**Theme:** wrapping up. The benchmark scripts were published so that
others can rerun the campaign, and CI's failure on #618 was analyzed.
**Key outputs:**
- `bench/` (new):
  - the four Python scripts, byte for byte as they ran;
  - `run_bench.sh`, now finding the other scripts next to itself and the
    SeaHorn checkout through `SEAHORN_SRC`;
  - `setup.sh` (new), which fetches SV-COMP at `svcomp26` (only the
    folders used) and puts `p0046.c` and the published manifest next to
    them;
  - a README with the requirements, the commands, each part's run time,
    and the known Linux gaps (`ru_maxrss` units; `sysctl`/`sw_vers` in the
    machine report).
- Tested on 2026-12-16:
  - a fresh `setup.sh` gave the same commit;
  - `bench_manifest.py` on it wrote the published manifest byte for byte;
  - `run_bench.sh prepare timed` on 4 tasks matched the published inputs,
    answers and run order (BENCH PASS);
  - the README's checker command reproduced `check-untimed.txt`
    exactly.
- CI on #618 (run 47895126847, 2026-12-07): the `bitwuzla` job failed on
  one check, `units_bitwuzla.cpp:4159` `CHECK(factored)`, with `z2 = 0`
  after a 1 ms time-out. This is the same pattern as the 2026-12-02 failure
  and the Z3 5.1.0 bug in OPEN_PROBLEMS E2. The test's label prints the
  solver as a pointer, so the log can't say which solver failed. The next
  step (opsem/opsem2 with Bitwuzla) was skipped. Recorded in E2, not fixed.
**Status:** paused; the user is finishing the URA.
**Next-session pickup candidates:**
- the CI fix for E2;
- the SeaHorn issues found by the benchmark (OPEN_PROBLEMS B5 and B7 to
  B13);
- making the scripts run on Linux;
- the Bitwuzla features the user picks with the professor.

## 2026-12-16 to 2026-12-18

[OBS 2026-12-18] **Theme** Finish local Bitwuzla support through plan
3.8 with floating point deferred. See `weekly/2026-W51.md`.

[OBS 2026-12-18] **Key outputs**
- Assertion cores, experimental interpolants, CNF/AIGER export,
  quantified model values and single-loop `sea bpf-inc` with the
  generic Bitwuzla and Z3 adapters. The 3.7 survey records the options.
- `2026-12-18-phase-3-verification.md` records 26 passing checks at
  `fb62b03e` on `bitwuzla-support` and the two unchanged opsem failures
  within the baseline. See `2026-12-18-phase-3-coverage.md` for the
  separate informational coverage result and follow-up probes.
- `0e1c21af` narrows the Z3 5.1.0 timeout test exception to one model
  check. Use the main workspace for the repaired driver and scripts.

[FACT] **Corrections** Model preparation can solve again before sat
returns (`2026-12-17-step-3.6-quantified-bv.md`). A store snapshot
alone cannot isolate all exit state. The random programs alternated
modes, 75 per mode for each solver. The separate small-system check
ran each input both ways (`2026-12-17-step-3.8-incremental-bmc.md`).

[OBS 2026-12-18] **Status** Local implementation and revised checks
complete for 3.3–3.6 and 3.8. The combined run used independent finite
enumeration without new source mutations. Older mutation results apply
only to their original revisions. The six commits from `bd5d3732`
through `fb62b03e` were pushed to `MidVC/seahorn:bitwuzla-support`.
SeaHorn PR #618 picked up the tested revision and started CI.

[OPEN] **Next session** See
`loose-ends/parked.md` for floating-point scope (3.7), the matched
incremental study (4.2) and the Z3 retry issue (E2).
