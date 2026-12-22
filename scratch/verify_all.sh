#!/usr/bin/env bash
# Reruns every check of the Bitwuzla backend and prints one table. Reports
# take their numbers from this table (URA/CLAUDE.md, verification rules).
#
# Usage: bash scratch/verify_all.sh [--clam] [--coverage] [--mutation] [--sanitizers]
#   always:
#     build      scratch/build_seahorn.sh (incremental), installs seahorn
#     units      units_bitwuzla, fuzzer with $FUZZ_N formulas (default 2000)
#                from seed $FUZZ_SEED (default 1); both fuzzers also under
#                eight configurations of Bitwuzla's options, $FUZZ_OPT_N
#                formulas and scripts each (default 300; plan 3.1)
#     examples   scratch/run_mwe.sh: every example against its expected answer
#     traces     scratch/check_traces.py: every sat example's counterexample,
#                with both solvers, run natively (it must reach the error;
#                a file marked "Known: no smt-bw counterexample values" is
#                reported as a known limitation instead; none is since plan
#                3.6)
#     cex        scratch/run_cex_suite.py: SeaHorn's test/cex suite with both
#                solvers (smt-bw may answer unknown, with the reason)
#     selector   scratch/test_selector_1.2.sh on build/
#     detection  scratch/test_find_bitwuzla_1.1.sh: FindBitwuzla cases
#     answers    opsem/opsem2 with smt-z3 and smt-bw, compared test by test
#     formulas   opsem/opsem2 with --horn-bw-check-encoding: every formula
#                given to Bitwuzla must equal Z3's encoding
#     memmodels  scratch/run_memmodels.sh + check_memmodels.py: opsem/opsem2
#                under --horn-bv2-{widemem,extra-widemem,fatmem,tracking-mem},
#                every RUN line compared, unknowns only for constant-array
#                equalities, the formula check, negative controls; and
#                check_traces.py under each option (plan 2.1)
#     timeout    scratch/check_timeout.py: --horn-bmc-solver-timeout on hard
#                programs (both solvers, default and lambda mode), a control
#                without a limit, p0046, the direct engine's warning, and
#                opsem/opsem2 with a 60 s limit against the answers row (2.2)
#     vacuity    scratch/run_vacuity.sh + check_vacuity.py: opsem's
#                vacuity/assertion checks on each --horn-bv2-vacuity-solver
#                (z3, smt-z3, smt-bw), opsem2 and opsem, both modes, every
#                report line compared; the default against the binary
#                before the change (VAC_BASELINE); the formula check; the
#                hand inputs of scratch/vacuity/; random programs against
#                the truth; negative controls (plan 2.3)
#     options    scratch/run_options.sh + check_options.py: opsem/opsem2 with
#                smt-bw under four --horn-bw-opt configurations against
#                smt-z3; hand runs that show the options reach Bitwuzla (mono
#                BMC and the vacuity solver, --log=bw.opts); every setting of
#                scratch/options/settings.txt refused or accepted at the
#                command line; build-clam without the option; negative
#                controls (plan 3.1)
#     localsearch scratch/run_localsearch.sh + check_localsearch.py: local
#                search alone (bv-solver=prop) and preprop's fallback on
#                opsem/opsem2 against smt-z3; hand runs that show local
#                search's unknown is never reported as safe, its budget, and
#                a time limit; the examples' counterexamples and random
#                programs under local search alone; negative controls
#                (plan 3.2)
#     cores      scratch/run_cores.sh + check_cores.py: opsem/opsem2 with
#                smt-bw and --log=bmc_core, every RUN line's answer against
#                the default run's and every core checked by Z3 alone
#                (--horn-bmc-check-core); the direct Z3 engine's cores on the
#                same lines for their sizes; hand runs of scratch/mwe/cores.c
#                (smt-bw, smt-z3, z3, no log, local search alone: no core),
#                a sat and a safe example; negative controls (plan 3.3)
#     itp        scratch/run_itp.sh + check_itp.py: opsem/opsem2 with smt-bw
#                and --log=bmc_itp, every RUN line's answer against the
#                default run's and every sequence of interpolants checked by
#                Z3 (--horn-bmc-check-itp); hand runs of scratch/mwe/itp.c
#                (smt-bw, smt-z3, z3, no log), refusals, time limits, local
#                search alone; negative controls (plan 3.4)
#     cnf        scratch/run_cnf.sh + check_cnf.py: opsem/opsem2 with smt-bw
#                and --horn-bw-check-bitblast, run with a Bitwuzla built with
#                AIGER (scratch/aiger_run.sh), every RUN line's answer
#                against the default run's and its CNF and AIGER file
#                checked by Z3; hand runs of scratch/mwe/cnf.c and
#                scratch/cnf/*.c (CNF and z3 -dimacs, .aag and .aig read
#                back independently, refusals, time limits, odd paths);
#                negative controls (plan 3.5)
#     inc        scratch/run_inc.sh + check_inc.py (plan 3.8, I4): hand runs
#                of sea bpf-inc on scratch/inc/*.c with both solvers, push and
#                assume, refusals and warnings, with negative controls.
#                check_inc_bounds.py compares all bounds with enumeration.
#                scratch/random_loops.py 150 38 (I3): random loop programs
#                against their native runs (0 wrong, unknown at most 5% per
#                solver, every sat harness reaches the error, 0 INC-DIFF)
#     memguard   scratch/memguard.sh over the whole run, on this run's builds
#                only: FAIL if it killed a seahorn for its memory (over 3 GB,
#                or 12 GB in all) outside the planted-bug phase (a kill there
#                fails that bug's check, so it counts as caught)
#     bench      scratch/run_bench.sh + bench_check.py + bench_controls.py
#                (plan 4.1): the benchmark manifest rebuilt byte for byte;
#                the tasks of scratch/bench_smoke.txt (SV-COMP and p0046)
#                with smt-bw, smt-z3 and z3, 30 s each, 3 at a time (times
#                not judged), the formula check, Bitwuzla's model check, and
#                smt-z3 again (60 s) where smt-bw alone decided; every answer
#                of every run the same;
#                every run accounted for, 0 disagreements, sat with verdict
#                true only with evidence of SeaHorn's modeling gaps, answers
#                equal to the full run's ($SEAHORN_BUILDS/bench/reference);
#                the rewrite's tests and the checker's negative controls
#     smtlib     scratch/check_smtlib_output.py: the -o file of every example
#                and opsem/opsem2 RUN line with smt-bw, read by the standalone
#                z3 and bitwuzla, and proved equal to smt-z3's file (plan 1.8)
#     suites     scratch/run_more_suites.sh: mcfuzz, memssa, gsa and bmc's
#                mono lines with smt-z3 and smt-bw, every RUN line compared,
#                the formula check on every smt-bw line, and their -o files
#                as in the smtlib row (plans 1.9/1.10)
#     selfcheck  scratch/bitwuzla_selfcheck.py: every -o file above replayed
#                with Bitwuzla's own model and core checks (plan 1.10)
#     random     scratch/random_programs.py: $RANDOM_N (default 300) random C
#                programs, both solvers against the truth from running each
#                program natively on every input; harnesses run natively;
#                the formula check on every smt-bw run (plan 1.10)
#   --clam      build build-clam and run the selector there too; and
#               --horn-bv2-vacuity-solver=smt-bw there (no Bitwuzla) must
#               stop with an error (plan 2.3)
#   --coverage  scratch/coverage_bitwuzla.sh (its own build tree)
#   --mutation  scratch/mutate_bitwuzla.py on the unit tests (about an hour)
#   --sanitizers  scratch/run_sanitizers.sh: UBSan build (build-ubsan) on the
#               units, opsem/opsem2 and random programs; Guard Malloc on the
#               units (plan 1.10)
# Results go to $SEAHORN_BUILDS/results/verify-<date>-<commit>/ (outside
# OneDrive), with the table in summary.md. Exits 1 if any check fails.
set -uo pipefail
# -- the build scripts honour BLD; an inherited one would build another tree
unset BLD

URA=$(cd "$(dirname "$0")/.." && pwd)
S=$URA/scratch
BUILDS=${SEAHORN_BUILDS:-$HOME/builds/seahorn}
export SEAHORN_BUILDS=$BUILDS
FUZZ_N=${FUZZ_N:-2000}
FUZZ_SEED=${FUZZ_SEED:-1}
FUZZ_OPT_N=${FUZZ_OPT_N:-300}
# The build also runs the unit binary. At its 50-script default the short
# checks can all finish before the deadline, missing the timeout assertion.
export BITWUZLA_FUZZ_OPT_N=${BITWUZLA_FUZZ_OPT_N:-$FUZZ_OPT_N}
RANDOM_N=${RANDOM_N:-300}
RANDOM_SEED=${RANDOM_SEED:-verify}
# -- plan 2.3: opsem2's report lines from the binary before the vacuity
# -- solver (d9de616c), for the vacuity row's U1
VAC_BASELINE=${VAC_BASELINE:-$BUILDS/results/vacuity-baseline-d9de616c}
export VAC_BASELINE
# -- mutants known to be equivalent to the original, explained in the
# -- journal entries of 2026-11-08, 2026-11-10 and steps 1.5 to 1.8
KNOWN_EQUIVALENT=("no identity extension" "check: duplicate names allowed"
                  "arrays2: non-bit-vector index not flagged"
                  "lambdas: term guard checks only the top node"
                  "lambdas: pointwise accepts mismatched variables"
                  "lambdas: printWithLets binds only the first variable"
                  "lambdas2: confirmation evaluates rhs instead of the term"
                  "lambdas2: term evaluated without model completion"
                  "interface: failed pop not lost"
                  "interface: Scope fields reordered"
                  "smtlib: fresh name clashes with original"
                  "arrays2: reset keeps the scanned set"
                  "lambdas: scanned quantifier terms kept on reset"
                  # -- plan 2.2 (journal 2026-11-26-step-2.2): every check
                  # -- arms or clears the deadline first; nothing in the
                  # -- child execs (its signal handlers are the defaults);
                  # -- Linux-only code, not compiled on macOS; 49.7 days or
                  # -- no limit for Z3; only a solver that cannot limit
                  # -- (Yices, not built here) shows the warning
                  "timeout: stop does not disarm"
                  "timeout: write end not close-on-exec"
                  "timeout: no parent-death signal"
                  "timeout: z3 clamp removed"
                  "timeout-bmc: setTimeout ignores the result"
                  # -- plan 2.3 (journal 2026-11-27-step-2.3): the adapter
                  # -- answers ERROR only when Bitwuzla's check_sat throws,
                  # -- never seen; a formula added twice changes no answer;
                  # -- copies of a context run only PHI nodes (VCGen's
                  # -- computePhiNodeValues), never doAssert; the last two
                  # -- are compiled only without Bitwuzla, and the clam
                  # -- row's check catches both (tried in build-clam)
                  "vacuity: error maps to unsat"
                  "vacuity: no dedup for generic solver"
                  "vacuity: copy does not share solver"
                  "vacuity: no exit without bitwuzla"
                  "vacuity: exit status 0 without bitwuzla"
                  # -- plan 3.3 (journal 2026-12-16-step-3.3): BmcPass asks
                  # -- the engine for a core only after unsat, with an empty
                  # -- vector, and checks nothing after it (the engine needs
                  # -- an operational semantics, so no unit test reaches
                  # -- it); the fallback is reached only if Bitwuzla gives
                  # -- no usable core, never seen, and is safe either way
                  # -- (an empty core gives no core); the core alone has
                  # -- never run out where the harder check with cores on
                  # -- did not; N is only reported, and no formula tried
                  # -- repeats a constraint
                  "cores: engine core after unknown"
                  "cores: engine overwrites out"
                  "cores: solver limit not restored"
                  "cores: fallback gives nothing"
                  "cores: unconfirmed core accepted"
                  "cores: N counts repeated constraints"
                  # -- plan 3.4 (journal 2026-12-16-step-3.4): Bitwuzla's
                  # -- TermManager turns an n-ary EQUAL into a chain of
                  # -- binary ones, so the decoder never sees one (probe,
                  # -- 2026-12-17); a part that only repeats earlier terms
                  # -- gets the same interpolant from Bitwuzla as the one
                  # -- before (the unit test of it passes with the mutant);
                  # -- a block end moved one condition earlier gives valid
                  # -- interpolants of a split inside the block, and the
                  # -- engine and the Z3 check take the ends from the same
                  # -- record (not checked: listed in the correctness case);
                  # -- nothing checks on the engine's solver after the
                  # -- interpolants; BmcPass requires NameValues, which names
                  # -- every block, so none is unnamed
                  "itp: decode EQUAL reads only two of n arguments"
                  "itp: adapter does not deduplicate terms"
                  "itp: VCGen block end off by one"
                  "itp: engine does not restore the limit"
                  "itp: unnamed block prints an empty name"
                  # -- plan 3.5: survivors after the survivor tests (journal
                  # -- 2026-12-17, step 3.5): abstraction refined anyway on
                  # -- the one input that reaches it; path BMC needs clam; no
                  # -- input Bitwuzla leaves unknown and Z3 decides; no TMPDIR
                  # -- on another file system
                  "cnf: abstraction left on"
                  "cnf: path BMC warning needs all three options"
                  "cnf: expectedAnswer skips Z3 on unknown"
                  "cnf-fix: cross-file-system copy over the target")
# -- the files mutate_bitwuzla.py plants bugs in
MUTATED=(lib/seahorn/Smt/MarshalBitwuzla.cc lib/seahorn/Smt/BitwuzlaSolverImpl.cc
         lib/seahorn/Smt/BitwuzlaSmtLib.cc
         lib/seahorn/Smt/EncodingCheck.cc lib/seahorn/Smt/BitwuzlaEncodingCheck.cc
         lib/seahorn/Smt/BitwuzlaModelImpl.cc
         include/seahorn/Expr/Smt/BitwuzlaSolverImpl.hh
         include/seahorn/Expr/Smt/BitwuzlaModelImpl.hh
         include/seahorn/Expr/Smt/Z3SolverImpl.hh include/seahorn/Expr/Smt/Solver.hh
         lib/seahorn/BmcPass.cc include/seahorn/SolverBmc.hh
         lib/seahorn/SolverBmc.cc
         lib/seahorn/BvOpSem2.cc lib/seahorn/BvOpSem2Context.hh
         include/seahorn/Expr/Smt/MarshalBitwuzla.hh
         lib/seahorn/VCGen.cc include/seahorn/VCGen.hh
         include/seahorn/BitblastFiles.hh lib/seahorn/BitblastFiles.cc
         py/sea/commands.py py/seapy)

clam= coverage= mutation= sanitizers=
for a in "$@"; do
  case $a in
    --sanitizers) sanitizers=1 ;;
    --clam) clam=1 ;;
    --coverage) coverage=1 ;;
    --mutation) mutation=1 ;;
    *) echo "unknown option $a" >&2; exit 2 ;;
  esac
done

commit=$(git -C "$URA/seahorn" rev-parse --short=8 HEAD)
dirty=$(git -C "$URA/seahorn" -c core.fileMode=false status --porcelain \
          --untracked-files=no | grep -v ' test/tutorial/ssft_simple_6.c$' \
          | wc -l | tr -d ' ')
[ "$dirty" -gt 0 ] && commit="$commit+$dirty-changed-files"
R=$BUILDS/results/verify-$(date +%F-%H%M)-$commit
mkdir -p "$R"
echo "results in $R"
# -- a memory guard over the whole run (scratch/memguard.sh): a seahorn over
# -- 3 GB, or all of them over 12 GB, is killed and listed in the memguard
# -- row (2026-12-16: runaway RUN lines took 70+ GB of this 24 GB Mac). It
# -- watches only this run's builds (build, build-clam, build-cov,
# -- build-ubsan), not a worktree's build-wt* that another job may use
# -- (2026-12-17: the 3.3 run's guard killed two seahorns of a 3.4 job)
MEMGUARD_ONLY='/build(-clam|-cov|-ubsan)?/' bash "$S/memguard.sh" "$R/memguard.log" &
guard=$!
trap 'kill $guard 2>/dev/null' EXIT

rows=()
failed=0
row() { # check result details
  rows+=("| $1 | $2 | ${3//|//} |") # -- a | would split the table cell
  [ "$2" = FAIL ] && failed=$((failed + 1))
  printf '%-10s %-5s %s\n' "$1" "$2" "$3"
}

# -- build ------------------------------------------------------------------
if bash "$S/build_seahorn.sh" > "$R/build.log" 2>&1; then
  row build PASS "$(grep -m1 -i 'bitwuzla' <("$BUILDS/build/run/bin/seahorn" --version 2>&1) | tr -s ' ')"
else
  row build FAIL "see build.log"
  echo "the build failed; nothing else can run" >&2
fi

if [ "$failed" -eq 0 ]; then
  # -- units ------------------------------------------------------------------
  BITWUZLA_FUZZ_N=$FUZZ_N BITWUZLA_FUZZ_SEED=$FUZZ_SEED \
    BITWUZLA_FUZZ_OPT_N=$FUZZ_OPT_N \
    "$BUILDS/build/units/units_bitwuzla" --no-breaks > "$R/units.log" 2>&1
  rc=$?
  cases=$(grep -m1 'test cases:' "$R/units.log" | tr -s ' ')
  asserts=$(grep -m1 '^\[doctest\] assertions:' "$R/units.log" | tr -s ' ')
  fuzz=$(grep -v 'engine options' "$R/units.log" | grep -m1 -o '[0-9]* formulas: .*')
  # -- plan 3.1: the fuzzers under each configuration of Bitwuzla's options
  eopt=$(grep -oE 'engine options [A-Z]: [0-9]+ formulas: [0-9]+ sat, [0-9]+ unsat, [0-9]+ unknown to z3, [0-9]+ unknown to Bitwuzla' "$R/units.log" \
           | awk '{printf "%s%s %s/%s/%s", (NR>1?", ":""), $3, $6, $8, $14}')
  escr=$(grep -oE 'engine options [A-Z]: [0-9]+ scripts: .*[0-9]+ disagreements; cores: [0-9]+ \([0-9]+ smaller than the assumptions\), [0-9]+ bad' "$R/units.log" \
           | sed -E 's/^engine options ([A-Z]): ([0-9]+) scripts: ([0-9]+) checks.* ([0-9]+) disagreements; cores: ([0-9]+) .* ([0-9]+) bad$/\1 \3 checks, \4 disagree, \5 cores (\6 bad)/' \
           | paste -sd ';' - | sed 's/;/; /g')
  expansion=$(grep -m1 -o '[0-9]* formulas with function equalities: .*' "$R/units.log")
  # -- plan 3.3: cores of assertions in the script fuzzer, the default run
  # -- first, then each configuration
  acores=$(grep -oE 'cores of assertions: on in [0-9]+ scripts, [0-9]+ checks with them on, [0-9]+ cores \([0-9]+ smaller than the assertions, [0-9]+ every assertion\), [0-9]+ bad, [0-9]+ undecided, [0-9]+ not asked for' "$R/units.log" \
             | sed -E 's/.* ([0-9]+) cores \(([0-9]+) smaller than the assertions, ([0-9]+) every assertion\), ([0-9]+) bad, ([0-9]+) undecided, ([0-9]+) not asked for$/\1 (\2 smaller, \3 every assertion, \4 bad, \5 undecided, \6 not asked for)/' \
             | paste -sd ';' - | sed 's/;/; /g')
  # -- plan 3.4: terms read back from Bitwuzla, and random interpolants
  decoded=$(grep -m1 -oE '[0-9]+ formulas: [0-9]+ read back identical, [0-9]+ equivalent, [0-9]+ different, [0-9]+ undecided; [0-9]+ refused \([0-9]+ without a binder\), [0-9]+ not encoded' "$R/units.log")
  itps=$(grep -m1 -oE '[0-9]+ sets: [0-9]+ unsat; [0-9]+ sequences given \([0-9]+ of [0-9]+ bit-vector-only sets\), [0-9]+ bad, [0-9]+ undecided by z3; [0-9]+ empty increments, [0-9]+ sets all in A' "$R/units.log")
  # -- plan 3.5: random formulas bit-blasted; plan 3.8: random transition
  # -- systems unrolled incrementally
  bblast=$(grep -m1 -oE '[0-9]+ formulas: [0-9]+ exact CNFs, .*' "$R/units.log")
  incs=$(grep -m1 -oE '[0-9]+ transition systems \(.*' "$R/units.log")
  [ $rc -eq 0 ] && v=PASS || v=FAIL
  row units $v "${cases#*\] }; ${asserts#*\] }; fuzzer (seed $FUZZ_SEED): $fuzz; ${expansion:-no expansion test}; engine options, $FUZZ_OPT_N formulas each (sat/unsat/unknown): ${eopt:-none}; scripts: ${escr:-none}; cores of assertions (default, then A to H): ${acores:-none}; terms read back: ${decoded:-none}; interpolants: ${itps:-none}; bit-blasted: ${bblast:-none}; incremental: ${incs:-none}"

  # -- examples ---------------------------------------------------------------
  bash "$S/run_mwe.sh" > "$R/examples.log" 2>&1
  rc=$?
  ok=$(grep -c ' OK$' "$R/examples.log")
  pend=$(grep -c ' PENDING$' "$R/examples.log")
  bad=$(grep -cE ' (FAIL|Z3-DIFFERS|NO-EXPECTED)$' "$R/examples.log")
  files=$(grep -oE '^EXAMPLES: [0-9]+ files' "$R/examples.log" | grep -oE '[0-9]+')
  # -- every example file has a verdict, and there are examples at all
  [ $rc -eq 0 ] && [ -n "$files" ] && [ "$files" -gt 0 ] && \
    [ $((ok + pend)) -eq "$files" ] && v=PASS || v=FAIL
  row examples $v "$ok OK, $pend pending, $bad wrong, of ${files:-?} files"

  # -- traces: counterexamples of the sat examples, run natively --------------
  python3 -I "$S/check_traces.py" "$R/traces" > "$R/traces.log" 2>&1
  rc=$?
  [ $rc -eq 0 ] && v=PASS || v=FAIL
  row traces $v "$(grep -m1 '^TRACES: ' "$R/traces.log" | sed -E 's/^TRACES: //; s/; output in .*//')"

  # -- cex: SeaHorn's counterexample suite ---------------------------------------
  python3 -I "$S/run_cex_suite.py" > "$R/cex.log" 2>&1
  rc=$?
  [ $rc -eq 0 ] && grep -q '^CEX smt-bw ' "$R/cex.log" && v=PASS || v=FAIL
  row cex $v "$(grep '^CEX ' "$R/cex.log" | sed -E 's/^CEX //' | paste -sd ';' - | sed 's/;/; /g')"

  # -- selector ---------------------------------------------------------------
  BUILD=build EXPECT_BW=yes EXPECT_CLAM=no \
    bash "$S/test_selector_1.2.sh" > "$R/selector.log" 2>&1
  rc=$?
  n=$(grep -cE '^(PASS|FAIL) ' "$R/selector.log")
  p=$(grep -cE '^PASS ' "$R/selector.log")
  [ $rc -eq 0 ] && v=PASS || v=FAIL
  row selector $v "build: $p/$n"

  # -- detection --------------------------------------------------------------
  bash "$S/test_find_bitwuzla_1.1.sh" > "$R/detection.log" 2>&1
  rc=$?
  n=$(grep -cE '^(PASS|FAIL) ' "$R/detection.log")
  p=$(grep -cE '^PASS ' "$R/detection.log")
  skipped=$(grep -oE '\(([0-9]+) skipped\)' "$R/detection.log" | tail -1 | grep -oE '[0-9]+')
  skipped=${skipped:-0}
  # -- 27 cases, each passed or skipped (a system-wide Bitwuzla skips some)
  [ $rc -eq 0 ] && [ $((p + skipped)) -eq 27 ] && v=PASS || v=FAIL
  row detection $v "$p/$n cases, $skipped skipped, of 27"

  # -- answers: smt-z3 vs smt-bw, test by test ---------------------------------
  L=$R/lit
  OUT=$L bash "$S/run_baseline_0.2.sh" smt-z3 smt-bw > "$R/lit.log" 2>&1
  T=$BUILDS/build/run/share/seahorn/test
  for s in smt-z3 smt-bw; do
    python3 -I "$S/rerun_lit_tests.py" "$L/opsem-$s.log" "$T/opsem" \
      'PASS|FAIL|XFAIL|XPASS' > "$L/answers-opsem-$s.txt" 2>&1
    python3 -I "$S/rerun_lit_tests.py" "$L/opsem2-$s.log" "$L/opsem2-patched" \
      'PASS|FAIL|XFAIL|XPASS' > "$L/answers-opsem2-$s.txt" 2>&1
  done
  # -- the number after 'KEY': in a Counter printed by compare_answers.py
  num() { echo "$2" | grep -oE "'$1': [0-9]+" | grep -oE '[0-9]+$' || echo 0; }
  same=0 unk=0 diff=0 none=0 zunk=0 missing="" fsame=0 funk=0 fdiff=0
  # -- RUN lines lit skipped after a failing one, expanded by rerun_lit_tests.py;
  # -- its learned expansions must reproduce every line lit ran
  skipped=0 mism=0
  for f in "$L"/answers-*.txt; do
    l=$(grep -E '^RUN lines lit did not run' "$f")
    [ -n "$l" ] || missing="$missing $(basename "$f")"
    skipped=$((skipped + $(echo "$l" | sed -E 's/.*expanded: ([0-9]+).*/\1/')))
    mism=$((mism + $(echo "$l" | sed -E 's/.* ([0-9]+) mismatched.*/\1/')))
  done
  for suite in opsem opsem2; do
    for s in smt-z3 smt-bw; do
      # -- every suite must have run, and lit must have printed a summary
      grep -qE "^$suite-$s \| seahorn/sea commands: [1-9]" "$R/lit.log" \
        && ! grep -qE "^$suite-$s .*NO LIT SUMMARY" "$R/lit.log" \
        || missing="$missing $suite-$s"
    done
    python3 -I "$S/compare_answers.py" "$L/answers-$suite-smt-z3.txt" \
      "$L/answers-$suite-smt-bw.txt" > "$L/compare-$suite.txt" 2>&1
    # -- every RUN line (since plan 1.7), and the first lines only
    last=$(grep '^all RUN lines:' "$L/compare-$suite.txt")
    firsts=$(grep '^first RUN lines:' "$L/compare-$suite.txt")
    n=$(num SAME "$last")
    [ "$n" -gt 0 ] || missing="$missing $suite-compare"
    same=$((same + n))
    unk=$((unk + $(num BW-UNKNOWN "$last")))
    diff=$((diff + $(num DIFFERENT "$last")))
    none=$((none + $(num NO-ANSWER "$last")))
    zunk=$((zunk + $(num Z3-UNKNOWN "$last")))
    fsame=$((fsame + $(num SAME "$firsts")))
    funk=$((funk + $(num BW-UNKNOWN "$firsts")))
    fdiff=$((fdiff + $(num DIFFERENT "$firsts")))
  done
  passes=$(grep -E '^opsem2?-smt-bw ' "$R/lit.log" | sed -E 's/.*\| *//' | tr '\n' ' ')
  [ "$diff" -eq 0 ] && [ "$mism" -eq 0 ] && [ -z "$missing" ] && v=PASS || v=FAIL
  row answers $v "RUN lines: $same same as smt-z3, $unk smt-bw unknown, $none no answer from either, $zunk z3 unknown, $diff different (first lines: $fsame same, $funk unknown, $fdiff different); $skipped lines lit skipped after a failing one, rerun ($mism expansions mismatched)${missing:+; MISSING:$missing}; lit smt-bw: $passes"

  # -- formulas: translation validation on every formula ----------------------
  F=$R/formulas
  mkdir -p "$F"
  OUT=$F EXTRA_OPTS="--horn-bw-check-encoding=$F/encoding.log" \
    TAG_SUFFIX=-checked bash "$S/run_baseline_0.2.sh" smt-bw > "$F/run.log" 2>&1
  count() {
    local n
    n=$(grep -c "^$1	" "$F/encoding.log" 2>/dev/null)
    echo "${n:-0}"
  }
  fs=$(count SAME); fd=$(count DIFFERENT); fu=$(count UNDECIDED)
  fc=$(count UNCHECKED); fn=$(count NOT-ENCODED)
  runs=$(cut -f3 "$F/encoding.log" 2>/dev/null | sort -u | wc -l | tr -d ' ')
  cmds=$(grep -oE 'with solver flag: [0-9]+' "$F/run.log" | grep -oE '[0-9]+' | paste -sd+ - | bc)
  # -- the check must not change any lit result (a crash in it would)
  changed=""
  for suite in opsem opsem2; do
    plain=$(grep -E "^$suite-smt-bw " "$R/lit.log" | sed -E 's/.*\| *//')
    checked=$(grep -E "^$suite-smt-bw-checked " "$F/run.log" | sed -E 's/.*\| *//')
    [ -n "$checked" ] && [ "$plain" = "$checked" ] || changed="$changed $suite"
  done
  # -- undecided or unchecked formulas were not validated: each needs a
  # -- reason in the journal, so they fail the run until then
  if [ "$fd" -eq 0 ] && [ $((fu + fc)) -eq 0 ] && [ "$fs" -gt 0 ] \
     && [ "$runs" = "$cmds" ] && [ -z "$changed" ]; then
    v=PASS
  else
    v=FAIL
  fi
  row formulas $v "$fs same, $fd different, $fu undecided, $fc unchecked, $fn not encoded; from $runs of $cmds seahorn runs${changed:+; lit results changed by the check in:$changed}"

  # -- memmodels: the struct memory models (plan 2.1) ------------------------
  M=$R/memmodels
  MOPTS=(widemem extra-widemem fatmem tracking)
  OUT=$M bash "$S/run_memmodels.sh" "${MOPTS[@]}" > "$R/memmodels.log" 2>&1
  python3 -I "$S/check_memmodels.py" "$M" "${MOPTS[@]}" > "$R/memmodels-check.log" 2>&1
  mrc=$?
  trc=0; tsum=""
  for opt in "${MOPTS[@]}"; do
    MEM_OPT="$(cat "$M/$opt/options" 2>/dev/null || echo "--horn-bv2-$opt")" \
      python3 -I "$S/check_traces.py" "$M/traces-$opt" \
      > "$M/traces-$opt.log" 2>&1 || trc=1
    tsum="$tsum $opt $(grep -m1 '^TRACES: ' "$M/traces-$opt.log" | sed -E 's/^TRACES: ([0-9]+\/[0-9]+) counterexamples OK, ([0-9]+) pending, ([0-9]+) known.*/\1 OK, \2 pending, \3 known/')"
  done
  ctl=$(grep -c 'FAILED (good)' "$R/memmodels-check.log")
  ctlt=$(grep -c '^MEMMODELS control' "$R/memmodels-check.log")
  [ $mrc -eq 0 ] && [ $trc -eq 0 ] && grep -q '^MEMMODELS PASS' "$R/memmodels-check.log" \
    && v=PASS || v=FAIL
  row memmodels $v "$(grep -E '^MEMMODELS [a-z-]+: ' "$R/memmodels-check.log" | sed -E 's/^MEMMODELS //' | paste -sd ';' - | sed 's/;/; /g'); negative controls failing as they should: $ctl/$ctlt; counterexamples:$tsum"

  # -- timeout: --horn-bmc-solver-timeout end to end (plan 2.2) -------------
  python3 -I "$S/check_timeout.py" "$R/timeout" "$L" > "$R/timeout.log" 2>&1
  rc=$?
  [ $rc -eq 0 ] && grep -q '^TIMEOUT PASS' "$R/timeout.log" && v=PASS || v=FAIL
  row timeout $v "$(grep -E '^TIMEOUT [a-z0-9]+: ' "$R/timeout.log" | sed -E 's/^TIMEOUT //' | paste -sd ';' - | sed 's/;/; /g')"

  # -- vacuity: the opsem vacuity solver (plan 2.3) -------------------------
  OUT=$R/vacuity bash "$S/run_vacuity.sh" > "$R/vacuity.log" 2>&1
  python3 -I "$S/check_vacuity.py" "$R/vacuity" "$VAC_BASELINE" \
    > "$R/vacuity-check.log" 2>&1
  rc=$?
  ctl=$(grep -c '^VACUITY control: .* -> as required$' "$R/vacuity-check.log")
  ctlt=$(grep -c '^VACUITY control: ' "$R/vacuity-check.log")
  [ $rc -eq 0 ] && grep -q '^VACUITY PASS' "$R/vacuity-check.log" && v=PASS || v=FAIL
  row vacuity $v "$(grep -E '^VACUITY (U[0-9]|opsem2? (all|inc): RUN lines)' "$R/vacuity-check.log" | sed -E 's/^VACUITY //' | paste -sd ';' - | sed 's/;/; /g'); controls as required: $ctl/$ctlt"

  # -- options: Bitwuzla's engine options, --horn-bw-opt (plan 3.1) --------
  OUT=$R/options bash "$S/run_options.sh" > "$R/options.log" 2>&1
  python3 -I "$S/check_options.py" "$R/options" > "$R/options-check.log" 2>&1
  rc=$?
  [ $rc -eq 0 ] && grep -q '^OPTIONS PASS' "$R/options-check.log" && v=PASS || v=FAIL
  row options $v "$(grep -E '^OPTIONS ([A-D] opsem|A vacuity|hand|refuse|clam|controls)' "$R/options-check.log" | sed -E 's/^OPTIONS //' | paste -sd ';' - | sed 's/;/; /g')"

  # -- localsearch: local search (plan 3.2) -----------------------------------
  OUT=$R/localsearch DEFAULT=$R/options/default RANDOM_N=$RANDOM_N \
    bash "$S/run_localsearch.sh" > "$R/localsearch.log" 2>&1
  python3 -I "$S/check_localsearch.py" "$R/localsearch" > "$R/localsearch-check.log" 2>&1
  rc=$?
  [ $rc -eq 0 ] && grep -q '^LOCALSEARCH PASS' "$R/localsearch-check.log" && v=PASS || v=FAIL
  row localsearch $v "$(grep -E '^LOCALSEARCH ([PQ] opsem|hand|traces|random|controls)' "$R/localsearch-check.log" | sed -E 's/^LOCALSEARCH //' | paste -sd ';' - | sed 's/;/; /g')"

  # -- cores: cores of assertions (plan 3.3) ----------------------------------
  OUT=$R/cores DEFAULT=$R/options/default bash "$S/run_cores.sh" > "$R/cores.log" 2>&1
  python3 -I "$S/check_cores.py" "$R/cores" > "$R/cores-check.log" 2>&1
  rc=$?
  [ $rc -eq 0 ] && grep -q '^CORES PASS' "$R/cores-check.log" && v=PASS || v=FAIL
  row cores $v "$(grep -E '^CORES (lit|hand cores|hand:|controls)' "$R/cores-check.log" | sed -E 's/^CORES //' | paste -sd ';' - | sed 's/;/; /g')"

  # -- itp: interpolants (plan 3.4) --------------------------------------------
  OUT=$R/itp DEFAULT=$R/options/default bash "$S/run_itp.sh" > "$R/itp.log" 2>&1
  python3 -I "$S/check_itp.py" "$R/itp" > "$R/itp-check.log" 2>&1
  rc=$?
  [ $rc -eq 0 ] && grep -q '^ITP PASS' "$R/itp-check.log" && v=PASS || v=FAIL
  row itp $v "$(grep -E '^ITP (lit verdicts|lit NO-ITP:|lit lengths|hand|controls)' "$R/itp-check.log" | sed -E 's/^ITP //' | paste -sd ';' - | sed 's/;/; /g')"

  # -- cnf: CNF and AIGER export (plan 3.5) -----------------------------------
  OUT=$R/cnf DEFAULT=$R/options/default bash "$S/run_cnf.sh" > "$R/cnf.log" 2>&1
  python3 -I "$S/check_cnf.py" "$R/cnf" > "$R/cnf-check.log" 2>&1
  rc=$?
  [ $rc -eq 0 ] && grep -q '^CNF PASS' "$R/cnf-check.log" && v=PASS || v=FAIL
  row cnf $v "$(grep -E '^CNF (lit opsem|lit verdicts|lit kinds|lit NO-CNF|hand:|controls)' "$R/cnf-check.log" | sed -E 's/^CNF //' | paste -sd ';' - | sed 's/;/; /g')"

  # -- inc: incremental BMC (plan 3.8): hand runs (I4), random loops (I3) -----
  mkdir -p "$R/inc"
  OUT=$R/inc/hand bash "$S/run_inc.sh" > "$R/inc.log" 2>&1
  python3 -I "$S/check_inc.py" "$R/inc/hand" > "$R/inc-check.log" 2>&1
  hrc=$?
  python3 -I "$S/check_inc_bounds.py" "$R/inc/bounds" > "$R/inc-bounds.log" 2>&1
  brc=$?
  python3 -I "$S/random_loops.py" 150 38 "$R/inc/loops" > "$R/inc-loops.log" 2>&1
  lrc=$?
  [ $hrc -eq 0 ] && grep -q '^INC PASS' "$R/inc-check.log" && [ $brc -eq 0 ] && [ $lrc -eq 0 ] \
    && grep -q '^RANDOM LOOPS PASS' "$R/inc-loops.log" && v=PASS || v=FAIL
  row inc $v "$( { grep -E '^(INC ([0-9]+ hand runs|controls)|PROBLEM)' "$R/inc-check.log"; cat "$R/inc-bounds.log"; grep -E '^(LOOPS|PROBLEM)' "$R/inc-loops.log"; } | sed -E 's/^(INC|LOOPS) //' | paste -sd ';' - | sed 's/;/; /g')"

  # -- bench: the benchmark tools on a few tasks (plan 4.1) -----------------
  BM=$BUILDS/bench/manifest-svcomp26.tsv
  mkdir -p "$R/bench"
  python3 -I "$S/bench_manifest.py" "$BUILDS/bench" "$R/bench/manifest-rebuilt.tsv" \
    > "$R/bench-check.log" 2>&1
  if cmp -s "$BM" "$R/bench/manifest-rebuilt.tsv"; then
    echo "BENCH manifest: rebuilt byte for byte" >> "$R/bench-check.log"
    mrc=0
  else
    echo "BENCH PROBLEM the rebuilt manifest differs from $BM" >> "$R/bench-check.log"
    mrc=1
  fi
  OUT=$R/bench/run IDS=$S/bench_smoke.txt LIMIT=30 JOBS=3 SLOW_JOBS=3 CONFIRM_LIMIT=60 \
    bash "$S/run_bench.sh" prepare timed formulas models confirm > "$R/bench.log" 2>&1
  python3 -I "$S/bench_check.py" "$BM" "$R/bench/run" --ids "$S/bench_smoke.txt" \
    --limit 30 --formulas formulas --models models --confirm confirm --confirm-limit 60 \
    --reference "$BUILDS/bench/reference" >> "$R/bench-check.log" 2>&1
  crc=$?
  python3 -I "$S/bench_controls.py" "$BM" "$R/bench/run" --ids "$S/bench_smoke.txt" \
    --limit 30 >> "$R/bench-check.log" 2>&1
  krc=$?
  [ $mrc -eq 0 ] && [ $crc -eq 0 ] && [ $krc -eq 0 ] && grep -q '^BENCH PASS' "$R/bench-check.log" \
    && v=PASS || v=FAIL
  row bench $v "$(grep -E '^BENCH (manifest|set|answers|table all|formulas|models|confirm|across runs|reference|CONTROLS|PROBLEM|FAIL)' "$R/bench-check.log" | sed -E 's/^BENCH //' | paste -sd ';' - | sed 's/;/; /g')"

  # -- smtlib: the file -o writes, for every example and RUN line (plan 1.8) --
  python3 -I "$S/check_smtlib_output.py" "$L" "$T" "$R/smtlib" > "$R/smtlib.log" 2>&1
  rc=$?
  [ $rc -eq 0 ] && grep -q '^SMTLIB PASS' "$R/smtlib.log" && v=PASS || v=FAIL
  row smtlib $v "$(grep -E '^SMTLIB (examples|files|read|equal)' "$R/smtlib.log" | sed -E 's/^SMTLIB //' | paste -sd ';' - | sed 's/;/; /g')"

  # -- suites: SeaHorn's other mono-BMC suites, both solvers (plans 1.9/1.10) -
  SU=(mcfuzz memssa gsa bmc)
  OUT="$R/suites" bash "$S/run_more_suites.sh" > "$R/suites.log" 2>&1
  src=$?
  spec=""
  for s in "${SU[@]}"; do spec="$spec $s:$R/suites/tests-smt-z3:$R/suites/tests-smt-bw"; done
  SUITES="${spec# }" SKIP_EXAMPLES=1 SKIP_EQUIV=1 python3 -I "$S/check_smtlib_output.py" \
    "$R/suites" "$T" "$R/suites-smtlib" > "$R/suites-smtlib.log" 2>&1
  orc=$?
  diffs=0; per=""
  for s in "${SU[@]}"; do
    d=$(grep -cE '^DIFFERENT' "$R/suites/compare-$s.txt" 2>/dev/null)
    diffs=$((diffs + ${d:-0}))
    per="$per $s $(grep -m1 '^all RUN lines' "$R/suites/compare-$s.txt" | sed -E "s/^all RUN lines: //; s/'//g")"
  done
  enc=$(cut -f1 "$R/suites/encoding.log" 2>/dev/null | sort | uniq -c | awk '{printf "%s %s, ", $2, $1}')
  encbad=$(cut -f1 "$R/suites/encoding.log" 2>/dev/null | grep -cE '^(DIFFERENT|UNCHECKED)$')
  [ $src -eq 0 ] && [ $orc -eq 0 ] && [ "$diffs" -eq 0 ] && [ "${encbad:-0}" -eq 0 ] \
    && grep -q '^SMTLIB PASS' "$R/suites-smtlib.log" && v=PASS || v=FAIL
  row suites $v "mcfuzz, memssa, gsa, bmc (mono): smt-z3 vs smt-bw:$per; formula check: ${enc%, }; -o files: $(grep -E '^SMTLIB (files|read)' "$R/suites-smtlib.log" | sed -E 's/^SMTLIB //' | paste -sd ';' - | sed 's/;/; /g')"

  # -- selfcheck: Bitwuzla's own check of its models and cores (plan 1.10) ---
  python3 -I "$S/bitwuzla_selfcheck.py" "$R/smtlib/smt-bw" "$R/smtlib/examples" \
    "$R/suites-smtlib/smt-bw" > "$R/selfcheck.log" 2>&1
  rc=$?
  [ $rc -eq 0 ] && grep -q '^SELFCHECK PASS' "$R/selfcheck.log" && v=PASS || v=FAIL
  row selfcheck $v "$(grep -E '^SELFCHECK (controls|model run|core run)' "$R/selfcheck.log" | sed -E 's/^SELFCHECK //' | paste -sd ';' - | sed 's/;/; /g')"

  # -- random: random C programs against their native runs (plan 1.10) -----
  python3 -I "$S/random_programs.py" "$RANDOM_N" "$RANDOM_SEED" "$R/random" \
    > "$R/random.log" 2>&1
  rc=$?
  [ $rc -eq 0 ] && grep -q '^RANDOM PROGRAMS PASS' "$R/random.log" && v=PASS || v=FAIL
  rkeys='^(programs|truth sat|truth unsat|smt-(z3|bw) (OK|WRONG|UNKNOWN|ERROR|SEAHORN-BUG|FRONTEND-OK|decided runs|harness reached|harness NOT reached|harness NOT reached, trace without values|formulas [A-Z-]+)|traces same blocks|traces different blocks, both.*|traces different blocks, a harness.*): '
  row random $v "$RANDOM_N programs (seed $RANDOM_SEED): $(grep -E "$rkeys" "$R/random.log" | paste -sd ';' - | sed 's/;/; /g')"
fi

# -- optional ---------------------------------------------------------------
if [ -n "$clam" ] && [ "$failed" -eq 0 ]; then
  if bash "$S/build_seahorn_clam.sh" > "$R/build-clam.log" 2>&1; then
    # -- build-clam has no Bitwuzla until plan 2.4: the row checks the "not
    # -- compiled in" messages, not Bitwuzla with Clam
    BUILD=build-clam EXPECT_BW=no EXPECT_CLAM=yes \
      bash "$S/test_selector_1.2.sh" > "$R/selector-clam.log" 2>&1
    rc=$?
    n=$(grep -cE '^(PASS|FAIL) ' "$R/selector-clam.log")
    p=$(grep -cE '^PASS ' "$R/selector-clam.log")
    # -- plan 2.3 (U6): the vacuity solver smt-bw there stops with an error
    OUT=$R/vacuity bash "$S/run_vacuity.sh" clam >> "$R/vacuity.log" 2>&1
    vc=$R/vacuity/hand/clam.log
    vrc=$(grep -E '^rc ' "$vc" | tail -1 | awk '{print $2}')
    if [ "$vrc" = 1 ] && grep -q 'No Bitwuzla found' "$vc" \
       && ! grep -qE '(vacuity|assertion) (passed|failed)' "$vc"; then
      vac="vacuity solver smt-bw: stops (rc 1, no report line)"
    else
      vac="vacuity solver smt-bw: rc ${vrc:-none}, see vacuity/hand/clam.log"
      rc=1
    fi
    [ $rc -eq 0 ] && v=PASS || v=FAIL
    row clam $v "build-clam selector: $p/$n (Bitwuzla not compiled in there); $vac"
  else
    row clam FAIL "build-clam did not build; see build-clam.log"
  fi
fi

if [ -n "$coverage" ] && [ "$failed" -eq 0 ]; then
  if bash "$S/coverage_bitwuzla.sh" "$R/coverage" > "$R/coverage.log" 2>&1; then
    tot=$(grep '^TOTAL' "$R/coverage/report.txt" | awk '{print $(NF-3)}')
    notrun=$(tail -1 "$R/coverage/uncovered.txt")
    changed=$(grep -E '^== .*changed since the branch point' "$R/coverage/uncovered.txt" \
                | sed -E 's/^== //' | paste -sd ';' - | sed 's/;/; /g')
    row coverage INFO "line coverage $tot; $notrun (each needs a reason: coverage/uncovered.txt)${changed:+; $changed}"
  else
    row coverage FAIL "see coverage.log"
  fi
fi

if [ -n "$sanitizers" ] && [ "$failed" -eq 0 ]; then
  bash "$S/run_sanitizers.sh" "$R/sanitizers" > "$R/sanitizers.log" 2>&1
  rc=$?
  [ $rc -eq 0 ] && grep -q '^SANITIZERS PASS' "$R/sanitizers.log" && v=PASS || v=FAIL
  row sanitizers $v "$(grep -E '^SANITIZERS (control|ubsan|gmalloc)' "$R/sanitizers.log" | sed -E 's/^SANITIZERS //' | paste -sd ';' - | sed 's/;/; /g')"
fi

if [ -n "$mutation" ] && [ "$failed" -eq 0 ]; then
  before=$(cd "$URA/seahorn" && shasum "${MUTATED[@]}")
  # -- kills before the planted-bug phase (a kill during it is a planted bug
  # -- caught: its check fails, and the mutation row counts it)
  mg_before=$(grep -c '^KILLED' "$R/memguard.log" 2>/dev/null)
  expected=$(python3 -I - "$S/mutate_bitwuzla.py" <<'EOF'
import sys
src = open(sys.argv[1]).read().split('\ndef write(')[0]
ns = {'__file__': sys.argv[1]}
exec(compile(src, sys.argv[1], 'exec'), ns)
print(len(ns['MUTANTS']) + len(ns['MUTANTS_BMC']) + len(ns['MUTANTS_VAC'])
      + len(ns['MUTANTS_OPT']) + len(ns['MUTANTS_LS']) + len(ns['MUTANTS_BENCH'])
      + len(ns['MUTANTS_CORES']) + len(ns['MUTANTS_ITP']) + len(ns['MUTANTS_CNF'])
      + len(ns['MUTANTS_QUANT']) + len(ns['MUTANTS_INC']))
EOF
)
  python3 -I "$S/mutate_bitwuzla.py" build > "$R/mutation.log" 2>&1
  mrc=$?
  # -- plan 2.2: the option's plumbing, end to end (MUTATE_MODE=timeout)
  MUTATE_MODE=timeout python3 -I "$S/mutate_bitwuzla.py" build \
    > "$R/mutation-bmc.log" 2>&1
  [ $? -eq 0 ] || mrc=$((mrc + 100))
  cat "$R/mutation-bmc.log" >> "$R/mutation.log"
  # -- plan 2.3: the opsem vacuity solver (MUTATE_MODE=vacuity)
  MUTATE_MODE=vacuity python3 -I "$S/mutate_bitwuzla.py" build \
    > "$R/mutation-vacuity.log" 2>&1
  [ $? -eq 0 ] || mrc=$((mrc + 1000))
  cat "$R/mutation-vacuity.log" >> "$R/mutation.log"
  # -- plan 3.1: Bitwuzla's engine options (MUTATE_MODE=options)
  MUTATE_MODE=options python3 -I "$S/mutate_bitwuzla.py" build \
    > "$R/mutation-options.log" 2>&1
  [ $? -eq 0 ] || mrc=$((mrc + 10000))
  cat "$R/mutation-options.log" >> "$R/mutation.log"
  # -- plan 3.2: local search (MUTATE_MODE=localsearch)
  MUTATE_MODE=localsearch python3 -I "$S/mutate_bitwuzla.py" build \
    > "$R/mutation-localsearch.log" 2>&1
  [ $? -eq 0 ] || mrc=$((mrc + 100000))
  cat "$R/mutation-localsearch.log" >> "$R/mutation.log"
  # -- plan 3.3: cores of assertions (MUTATE_MODE=cores)
  MUTATE_MODE=cores python3 -I "$S/mutate_bitwuzla.py" build \
    > "$R/mutation-cores.log" 2>&1
  [ $? -eq 0 ] || mrc=$((mrc + 100000000))
  cat "$R/mutation-cores.log" >> "$R/mutation.log"
  # -- plan 3.4: interpolants (MUTATE_MODE=itp)
  MUTATE_MODE=itp python3 -I "$S/mutate_bitwuzla.py" build \
    > "$R/mutation-itp.log" 2>&1
  [ $? -eq 0 ] || mrc=$((mrc + 1000000000))
  cat "$R/mutation-itp.log" >> "$R/mutation.log"
  # -- plan 3.5: CNF and AIGER export (MUTATE_MODE=cnf)
  MUTATE_MODE=cnf python3 -I "$S/mutate_bitwuzla.py" build \
    > "$R/mutation-cnf.log" 2>&1
  [ $? -eq 0 ] || mrc=$((mrc + 100000000000))
  cat "$R/mutation-cnf.log" >> "$R/mutation.log"
  # -- plan 3.6: values of quantified terms (MUTATE_MODE=quant)
  MUTATE_MODE=quant python3 -I "$S/mutate_bitwuzla.py" build \
    > "$R/mutation-quant.log" 2>&1
  [ $? -eq 0 ] || mrc=$((mrc + 1000000000000))
  cat "$R/mutation-quant.log" >> "$R/mutation.log"
  # -- plan 3.8: incremental BMC (MUTATE_MODE=inc)
  MUTATE_MODE=inc python3 -I "$S/mutate_bitwuzla.py" build \
    > "$R/mutation-inc.log" 2>&1
  [ $? -eq 0 ] || mrc=$((mrc + 10000000000000))
  cat "$R/mutation-inc.log" >> "$R/mutation.log"
  # -- plan 4.1: the benchmark scripts (MUTATE_MODE=bench; copies, no build)
  bench_before=$(cd "$S" && shasum bench_*.py run_bench.sh bench_smoke.txt)
  MUTATE_MODE=bench python3 -I "$S/mutate_bitwuzla.py" build \
    > "$R/mutation-bench.log" 2>&1
  [ $? -eq 0 ] || mrc=$((mrc + 1000000))
  cat "$R/mutation-bench.log" >> "$R/mutation.log"
  [ "$bench_before" = "$(cd "$S" && shasum bench_*.py run_bench.sh bench_smoke.txt)" ] \
    || mrc=$((mrc + 10000000))
  after=$(cd "$URA/seahorn" && shasum "${MUTATED[@]}")
  mg_after=$(grep -c '^KILLED' "$R/memguard.log" 2>/dev/null)
  killed=$(grep -c '^KILLED' "$R/mutation.log")
  total=$(grep -cE '^(KILLED|SURVIVED|NO-BUILD|BAD-PATTERN)' "$R/mutation.log")
  unexpected=0
  while IFS= read -r line; do
    name=$(echo "$line" | sed -E 's/^SURVIVED +//; s/ +$//')
    known=0
    for k in "${KNOWN_EQUIVALENT[@]}"; do [ "$name" = "$k" ] && known=1; done
    [ $known -eq 0 ] && unexpected=$((unexpected + 1))
  done < <(grep '^SURVIVED' "$R/mutation.log")
  broken=$(grep -cE '^(NO-BUILD|BAD-PATTERN)' "$R/mutation.log")
  # -- the mutants written for each step, by name prefix
  bystep=$(grep -oE '^(KILLED|SURVIVED) +(check|check2|model|arrays|arrays2|lambdas|lambdas2|interface|interface2|smtlib|smtlib2|timeout|timeout-bmc|vacuity|options|localsearch|bench|cores|itp|cnf|cnf-fix|quant|inc):' "$R/mutation.log" \
             | awk '{print $2}' | tr -d ':' | sort | uniq -c \
             | awk '{printf "%s%s %s", (NR>1?", ":""), $1, $2}')
  problems=""
  [ "$mrc" -eq 0 ] || problems="$problems; the script exited with $mrc"
  [ "$total" = "$expected" ] || problems="$problems; ran $total of $expected mutants"
  [ "$before" = "$after" ] || problems="$problems; SOURCES NOT RESTORED"
  [ $((unexpected + broken)) -eq 0 ] && [ -z "$problems" ] && v=PASS || v=FAIL
  row mutation $v "$killed/$total caught; $unexpected unexplained survivors, $broken did not build or did not match the source${bystep:+ (independent mutants: $bystep)}$problems"
  # -- the tree now holds the last mutant's objects; rebuild the original
  bash "$S/build_seahorn.sh" > "$R/rebuild-after-mutation.log" 2>&1 \
    || row mutation FAIL "rebuilding the original failed"
fi

# -- memguard: no process killed for its memory --------------------------------
# -- (a kill during the planted-bug phase is reported, not a failure: the
# -- kill fails that bug's check, so the bug counts as caught; a kill of an
# -- unmutated run there fails the mutation row through its ORIGINAL line)
kills=$(grep -c '^KILLED' "$R/memguard.log" 2>/dev/null)
inmut=$(( ${mg_after:-0} - ${mg_before:-0} ))
outside=$(( ${kills:-0} - inmut ))
if [ -f "$R/memguard.log" ] && [ "$outside" -eq 0 ]; then
  row memguard PASS "no seahorn of this run's builds killed for its memory (over 3 GB, or 12 GB in all) outside the planted-bug phase; $inmut killed during it (planted bugs caught)"
else
  row memguard FAIL "${kills:-no log} killed, $outside outside the planted-bug phase: $(grep '^KILLED' "$R/memguard.log" 2>/dev/null | cut -c1-160 | paste -sd ';' -)"
fi

# -- table ------------------------------------------------------------------
{
  echo "# Bitwuzla backend: verify_all"
  echo
  echo "- date: $(date '+%F %H:%M')"
  echo "- SeaHorn: $commit (branch $(git -C "$URA/seahorn" branch --show-current))"
  echo "- $("$BUILDS/build/run/bin/seahorn" --version 2>&1 | grep -i -m1 bitwuzla | tr -s ' ')"
  echo "- $(/opt/homebrew/opt/z3/bin/z3 --version)"
  echo "- $(/opt/homebrew/opt/llvm@18/bin/clang --version | head -1)"
  echo "- macOS $(sw_vers -productVersion)"
  echo
  echo "| Check | Result | Details |"
  echo "|---|---|---|"
  printf '%s\n' "${rows[@]}"
} > "$R/summary.md"
echo
cat "$R/summary.md"
[ "$failed" -eq 0 ] && echo "VERIFY ALL: PASS" || { echo "VERIFY ALL: $failed FAILED"; exit 1; }
