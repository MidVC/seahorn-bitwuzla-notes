#!/usr/bin/env bash
# Line coverage of the Bitwuzla files, from units_bitwuzla, the smt-bw lit
# runs of opsem and opsem2, the counterexamples of the examples
# (check_traces.py) and SeaHorn's test/cex suite (run_cex_suite.py). Uses clang's source-based coverage on its own
# build tree, build-cov, next to the main one (outside OneDrive).
#
# Usage: bash scratch/coverage_bitwuzla.sh [OUT]
#   OUT defaults to $SEAHORN_BUILDS/results/coverage-<date>. It gets
#   report.txt (per file), uncovered.txt (every line not run, with its
#   text), show.txt (annotated sources), units.log and lit/.
#   NO_BUILD=1 skips the configure and build steps. COV_BUILD names the build
#   tree (default build-cov).
# Since plan 2.3 it also reports CHANGED files (SeaHorn files our branch
# changes; BvOpSem2.cc, the vacuity solver), but only their lines changed
# since the branch left upstream/dev18 (git merge-base), from opsem2 with
# each generic vacuity solver and the hand inputs in scratch/vacuity/.
# Since plan 3.3 CHANGED also has BmcPass.cc and SolverBmc.cc (cores of
# assertions), run by the smt-bw lit run with --log=bmc_core and by hand runs
# of scratch/mwe/cores.c that get no core (smt-z3, local search alone).
# Since plan 3.4 CHANGED also has VCGen.cc (where each block ends), and
# interpolants run in a second smt-bw lit run with --log=bmc_itp (each
# sequence checked by Z3), and in hand runs that give none (smt-z3, the
# direct z3 engine, a refusal, a check that runs out, local search alone).
# Since plan 3.5 FILES also has BitblastFiles.cc (the AIGER reader), and the
# bit-blasted files run in the unit tests again with a Bitwuzla built with
# AIGER (units_bitwuzla-aiger, scratch/aiger_run.sh), in a third smt-bw lit
# run with --horn-bw-check-bitblast from build-cov/run-aiger, and in
# scratch/run_cnf.sh's hand runs.
set -euo pipefail

URA=$(cd "$(dirname "$0")/.." && pwd)
SRC=$URA/seahorn
BUILDS=${SEAHORN_BUILDS:-$HOME/builds/seahorn}
# -- COV_BUILD: the build tree under $BUILDS (another one for a worktree, so
# -- that build-cov stays configured for the main tree)
COV_BUILD=${COV_BUILD:-build-cov}
BLD=$BUILDS/$COV_BUILD
LLVM=/opt/homebrew/opt/llvm@18
BW=${BITWUZLA_HOME:-$HOME/opt/bitwuzla-0.9.1}
OUT=${1:-$BUILDS/results/coverage-$(date +%F)}
COV="-fprofile-instr-generate -fcoverage-mapping"

# -- the files whose coverage is reported
FILES=(
  lib/seahorn/Smt/MarshalBitwuzla.cc
  lib/seahorn/Smt/BitwuzlaSolverImpl.cc
  lib/seahorn/Smt/BitwuzlaSmtLib.cc
  lib/seahorn/Smt/BitwuzlaModelImpl.cc
  lib/seahorn/Smt/BitwuzlaEncodingCheck.cc
  lib/seahorn/Smt/EncodingCheck.cc
  lib/seahorn/BitblastFiles.cc
)
# -- plan 2.3: SeaHorn files we change, reported on their changed lines only
CHANGED=(
  lib/seahorn/BvOpSem2.cc
  lib/seahorn/BmcPass.cc
  lib/seahorn/SolverBmc.cc
  lib/seahorn/VCGen.cc
  tools/seahorn/seahorn.cpp
  include/seahorn/SolverBmc.hh
)
BASE=$(git -C "$SRC" merge-base HEAD upstream/dev18) \
  || { echo "ERROR: no merge base with upstream/dev18"; exit 1; }

if [ -z "${NO_BUILD:-}" ]; then
  # -- the configuration of scratch/build_seahorn.sh, plus coverage
  cmake -S "$SRC" -B "$BLD" -GNinja \
    -DCMAKE_BUILD_TYPE=RelWithDebInfo \
    -DCMAKE_C_COMPILER=$LLVM/bin/clang \
    -DCMAKE_CXX_COMPILER=$LLVM/bin/clang++ \
    -DCMAKE_C_FLAGS="$COV" \
    -DCMAKE_CXX_FLAGS="-nostdinc++ -I$LLVM/include/c++/v1 -D_LIBCPP_ENABLE_CXX17_REMOVED_UNARY_BINARY_FUNCTION $COV" \
    -DCMAKE_EXE_LINKER_FLAGS="-fprofile-instr-generate" \
    -DCMAKE_SHARED_LINKER_FLAGS="-fprofile-instr-generate" \
    -DBOOST_ROOT=/opt/homebrew/opt/boost \
    -DLLVM_DIR=$LLVM/lib/cmake/llvm \
    -DZ3_ROOT=/opt/homebrew/opt/z3 \
    -DCMAKE_INSTALL_PREFIX="$BLD/run" \
    -DBITWUZLA_HOME="$BW" \
    -DWITH_CLAM=OFF > /dev/null
  cmake --build "$BLD" --target install > "$BLD/build.log" 2>&1 \
    || { tail -30 "$BLD/build.log"; exit 1; }
  cmake --build "$BLD" --target units_bitwuzla >> "$BLD/build.log" 2>&1 \
    || { tail -30 "$BLD/build.log"; exit 1; }
fi

rm -rf "$OUT"
mkdir -p "$OUT/profiles"
# -- one profile per process; lit passes LLVM_PROFILE_FILE on to the tests
export LLVM_PROFILE_FILE="$OUT/profiles/%p-%m.profraw"

"$BLD/units/units_bitwuzla" --no-breaks > "$OUT/units.log" 2>&1 \
  || { echo "units_bitwuzla failed; see $OUT/units.log"; exit 1; }
# -- plan 3.5: the bit-blasted files again, with AIGER
bash "$URA/scratch/aiger_run.sh" "$COV_BUILD" > "$OUT/aiger_run.log" 2>&1 \
  || { echo "aiger_run.sh failed; see $OUT/aiger_run.log"; exit 1; }
"$BLD/units/units_bitwuzla-aiger" --no-breaks \
  "-tc=bitwuzla.AIGER read back as clauses,bitwuzla.bit-blasted files,bitwuzla.random bit-blasted files agree with z3" \
  > "$OUT/units-aiger.log" 2>&1 \
  || { echo "units_bitwuzla-aiger failed; see $OUT/units-aiger.log"; exit 1; }
n_units=$(ls "$OUT/profiles" | wc -l | tr -d ' ')

# -- with the formula check on, so that its hook in the adapter runs too;
# -- since plan 3.3 with cores of assertions (each checked by Z3) too
BUILD=$COV_BUILD OUT="$OUT/lit" \
  EXTRA_OPTS="--horn-bw-check-encoding=$OUT/encoding.log --log=bmc_core --horn-bmc-check-core=$OUT/cores-check.log" \
  bash "$URA/scratch/run_baseline_0.2.sh" smt-bw > "$OUT/lit.log" 2>&1
# -- plan 2.3: opsem2 (the vacuity check on) with each generic vacuity
# -- solver, and the hand inputs, with the dump of undecided checks
for vs in smt-bw smt-z3; do
  BUILD=$COV_BUILD OUT="$OUT/lit-vacuity-$vs" SUITES=opsem2 \
    EXTRA_OPTS="--horn-bv2-vacuity-solver=$vs" \
    bash "$URA/scratch/run_baseline_0.2.sh" smt-bw >> "$OUT/lit-vacuity.log" 2>&1
done
# -- (z3 too: the default solver's dump after an unknown, e.g.
# -- calloc_assert in lambda mode, is a changed line of BvOpSem2.cc)
for f in "$URA"/scratch/vacuity/*.ll; do
  for vs in smt-bw smt-z3 z3; do
    for mem in "" --horn-bv2-lambdas --horn-bv2-widemem; do
      ( cd "$(mktemp -d)" && "$BLD/run/bin/seahorn" --horn-solve --horn-bmc --horn-bv2 \
          --horn-bmc-engine=mono --horn-bmc-solver=smt-bw --horn-bv2-vacuity-check=all \
          --horn-bv2-vacuity-solver=$vs --log=opsem.dump.incassert $mem "$f" ) \
        >> "$OUT/vacuity-hand.log" 2>&1 || true
    done
  done
done
# -- plan 3.3: no core of assertions, from a solver that gives none (smt-z3)
# -- and from a check with cores on that is unknown (local search alone)
for a in "--horn-bmc-solver=smt-z3" "--horn-bmc-solver=smt-bw --horn-bw-opt=bv-solver=prop"; do
  ( cd "$(mktemp -d)" && PATH="$BLD/run/bin:$PATH" sea bpf -m64 --bmc=opsem $a \
      --log=bmc_core --horn-bmc-check-core="$OUT/cores-hand.check" \
      "$URA/scratch/mwe/cores.c" ) >> "$OUT/cores-hand.log" 2>&1 || true
done
# -- plan 3.4: interpolants, each sequence checked by Z3; then runs that
# -- give none
BUILD=$COV_BUILD OUT="$OUT/lit-itp" \
  EXTRA_OPTS="--log=bmc_itp --horn-bmc-check-itp=$OUT/itp-check.log" \
  bash "$URA/scratch/run_baseline_0.2.sh" smt-bw > "$OUT/lit-itp.log" 2>&1
for a in "--horn-bmc-solver=smt-z3" "--horn-bmc-solver=z3" \
         "--horn-bmc-solver=smt-bw --horn-bw-opt=bv-solver=prop"; do
  ( cd "$(mktemp -d)" && PATH="$BLD/run/bin:$PATH" sea bpf -m64 --bmc=opsem $a \
      --log=bmc_itp --horn-bmc-check-itp="$OUT/itp-hand.check" \
      "$URA/scratch/mwe/itp.c" ) >> "$OUT/itp-hand.log" 2>&1 || true
done
( cd "$(mktemp -d)" && PATH="$BLD/run/bin:$PATH" sea bpf -m64 --bmc=opsem \
    --horn-bmc-solver=smt-bw --log=bmc_itp --horn-bmc-itp-timeout=1 \
    --horn-bmc-check-itp="$OUT/itp-hand.check" "$URA/scratch/mwe/cores_slow.c" ) \
  >> "$OUT/itp-hand.log" 2>&1 || true
# -- plan 3.5: every smt-bw RUN line's CNF and AIGER file checked by Z3,
# -- from run-aiger; then the hand runs (refusals, time limits, odd paths)
BUILD=$COV_BUILD OUT="$OUT/lit-cnf" BIN_DIR="$BLD/run-aiger/bin" \
  EXTRA_OPTS="--horn-bw-check-bitblast=$OUT/cnf-check.log" \
  bash "$URA/scratch/run_baseline_0.2.sh" smt-bw > "$OUT/lit-cnf.log" 2>&1
BUILD=$COV_BUILD OUT="$OUT/cnf-hand" bash "$URA/scratch/run_cnf.sh" hand \
  > "$OUT/cnf-hand.log" 2>&1 || true
# Include both incremental modes and the refusal paths. Harness replay is
# judged on the non-instrumented build, like the counterexamples below.
OUT="$OUT/inc" bash "$URA/scratch/run_inc.sh" "$COV_BUILD" \
  > "$OUT/inc-hand.log" 2>&1 || exit 1
test -s "$OUT/inc/hand/fail_at3-smt-bw-push.check" || exit 1
test ! -s "$OUT/inc/memguard.log" || exit 1
n_lit=$(ls "$OUT/profiles" | wc -l | tr -d ' ')
# -- counterexamples: traces and harnesses (plan 1.5)
# -- (the instrumented runtime library does not link into a native harness)
BUILD=$COV_BUILD NO_RUN=1 python3 -I "$URA/scratch/check_traces.py" "$OUT/traces" \
  > "$OUT/traces.log" 2>&1 || { echo "check_traces.py failed; see $OUT/traces.log"; exit 1; }
# -- here only for coverage: its tests also run harnesses natively, which fails
# -- in this tree, so its verdict is the one verify_all.sh takes on build/
BUILD=$COV_BUILD python3 -I "$URA/scratch/run_cex_suite.py" > "$OUT/cex.log" 2>&1 || true
n_all=$(ls "$OUT/profiles" | wc -l | tr -d ' ')
echo "profiles: $n_units from units_bitwuzla, $((n_lit - n_units)) from lit, $((n_all - n_lit)) from counterexamples"
if [ "$n_lit" -le "$n_units" ] || [ "$n_all" -le "$n_lit" ]; then
  echo "ERROR: the lit or counterexample runs wrote no profiles (LLVM_PROFILE_FILE not passed?)"
  exit 1
fi

$LLVM/bin/llvm-profdata merge -sparse "$OUT"/profiles/*.profraw \
  -o "$OUT/merged.profdata"
rm -rf "$OUT/profiles"

objs=("$BLD/run/bin/seahorn" -object "$BLD/units/units_bitwuzla")
srcs=()
for f in "${FILES[@]}"; do srcs+=("$SRC/$f"); done

$LLVM/bin/llvm-cov report "${objs[@]}" -instr-profile "$OUT/merged.profdata" \
  "${srcs[@]}" > "$OUT/report.txt"
$LLVM/bin/llvm-cov show "${objs[@]}" -instr-profile "$OUT/merged.profdata" \
  -show-line-counts-or-regions "${srcs[@]}" > "$OUT/show.txt"
csrcs=()
for f in "${CHANGED[@]}"; do csrcs+=("$SRC/$f"); done
$LLVM/bin/llvm-cov export "${objs[@]}" -instr-profile "$OUT/merged.profdata" \
  -format=lcov "${srcs[@]}" "${csrcs[@]}" > "$OUT/coverage.lcov"
# -- the changed lines of CHANGED (new numbering), from git diff -U0
for f in "${CHANGED[@]}"; do
  git -C "$SRC" diff -U0 "$BASE" -- "$f" \
    | sed -nE "s|^@@ [^+]*\+([0-9]+)(,([0-9]+))? @@.*|$f \1 \3|p"
done > "$OUT/changed-lines.txt"

# -- every line with a count of 0, with its text (of CHANGED files, only
# -- the changed lines, and how many of those are instrumented)
python3 -I - "$OUT/coverage.lcov" "$SRC" "$OUT/changed-lines.txt" "${CHANGED[@]}" \
  > "$OUT/uncovered.txt" <<'EOF'
import sys
lcov, src, changed_file = sys.argv[1], sys.argv[2], sys.argv[3]
# -- every CHANGED file is filtered, even with no changed line (then none
# -- of its lines counts)
changed = {f: set() for f in sys.argv[4:]}
for l in open(changed_file):
    f, start, n = (l.split() + [''])[:3]
    n = 1 if n == '' else int(n)
    changed.setdefault(f, set()).update(range(int(start), int(start) + n))
cur, lines, seen = None, {}, {}
for l in open(lcov):
    l = l.strip()
    if l.startswith('SF:'):
        cur = l[3:]
        lines[cur], seen[cur] = [], 0
    elif l.startswith('DA:') and cur:
        n, c = l[3:].split(',')[:2]
        rel = cur[len(src) + 1:] if cur.startswith(src) else cur
        if rel in changed and int(n) not in changed[rel]:
            continue
        seen[cur] += 1
        if int(c) == 0:
            lines[cur].append(int(n))
total = 0
for f, ns in lines.items():
    text = open(f).read().split('\n')
    rel = f[len(src) + 1:] if f.startswith(src) else f
    what = (f' of {seen[f]} instrumented lines changed since the branch point'
            if rel in changed else '')
    print(f'== {rel}: {len(ns)} lines not run{what}')
    for n in sorted(ns):
        print(f'{rel}:{n}: {text[n - 1].strip()}')
    total += len(ns)
print(f'TOTAL {total} lines not run')
EOF

cat "$OUT/report.txt"
tail -1 "$OUT/uncovered.txt"
echo "COVERAGE DONE: $OUT"
