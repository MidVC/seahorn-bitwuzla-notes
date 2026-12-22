#!/usr/bin/env bash
# Plan step 0.2: lit regression baselines for the direct Z3 engine and the
# generic smt-z3 adapter. Later smt-bw runs are compared against smt-z3.
#
# Usage: bash scratch/run_baseline_0.2.sh [SOLVER_FLAG_VALUE ...]
#   default configs: z3direct (no flag) and smt-z3
#   e.g. bash scratch/run_baseline_0.2.sh smt-z3 smt-bw
#   BUILD=build-clam bash scratch/run_baseline_0.2.sh ...   # other build tree;
#   its outputs go to scratch/baseline-0.2/<BUILD>/
#   OUT=scratch/baseline-1.1 bash scratch/run_baseline_0.2.sh   # keep 0.2 intact
#   EXTRA_OPTS="--horn-bw-check-encoding=/tmp/x.log" TAG_SUFFIX=-checked \
#     bash scratch/run_baseline_0.2.sh smt-bw   # more seahorn options
#   SUITES=opsem2 bash scratch/run_baseline_0.2.sh smt-bw   # one suite only
#   LIT_JOBS=4 bash scratch/run_baseline_0.2.sh smt-bw   # lit's workers (default:
#     one per core)
#
# opsem2 note: the installed opsem2/lit.cfg only appends opsem_opts to
# %seabmc, but every opsem2 test uses %sea/%fpfsea. We therefore run a copy
# (scratch/baseline-0.2/opsem2-patched) whose lit.cfg also appends
# opsem_opts to %sea and %fpfsea. The SeaHorn tree is not modified.
set -euo pipefail

URA="$(cd "$(dirname "$0")/.." && pwd)"
BUILD="${BUILD:-build}"
BUILDS="${SEAHORN_BUILDS:-$HOME/builds/seahorn}"   # build trees, outside OneDrive
SEA_TEST="$BUILDS/$BUILD/run/share/seahorn/test"
if [ -z "${OUT:-}" ]; then
  # -- outside OneDrive (URA/CLAUDE.md); older runs are in URA/scratch/baseline-0.2
  OUT="$BUILDS/results/baseline-0.2"
  if [ "$BUILD" != build ]; then OUT="$OUT/$BUILD"; fi
fi
LIT="${LIT:-$HOME/opt/venvs/lit/bin/lit}"
# -- BIN_DIR: run sea/seahorn from there instead (plan 3.5: BUILD/run-aiger/bin,
# -- made by scratch/aiger_run.sh); lit finds them through PATH
export PATH="${BIN_DIR:-$BUILDS/$BUILD/run/bin}:/opt/homebrew/opt/llvm@18/bin:$PATH"

configs=("$@")
[ ${#configs[@]} -eq 0 ] && configs=(z3direct smt-z3)

mkdir -p "$OUT"
if [ ! -f "$OUT/opsem2-patched/lit.cfg" ]; then
  cp -R "$SEA_TEST/opsem2" "$OUT/opsem2-patched"
  python3 - "$OUT/opsem2-patched/lit.cfg" <<'EOF'
import sys
p = sys.argv[1]; s = open(p).read()
for old in ("'--bmc=opsem', '--horn-bv2-vacuity-check=all'\n      ]",
            "'--bmc=opsem', '--horn-bv2-vacuity-check=all'\n          ]"):
    assert old in s, old
    s = s.replace(old, old + " + [opsem_extra_params]", 1)
open(p, "w").write(s)
EOF
fi

suites=()
# -- SUITES (default "opsem opsem2") picks the suites (plan 2.3)
for name in ${SUITES:-opsem opsem2}; do
  case $name in
    opsem) suites+=("opsem:$SEA_TEST/opsem") ;;
    opsem2) suites+=("opsem2:$OUT/opsem2-patched") ;;
    *) echo "ERROR: unknown suite $name" >&2; exit 1 ;;
  esac
done

for cfg in "${configs[@]}"; do
  args=(-a --time-tests ${LIT_JOBS:+-j "$LIT_JOBS"})
  if [ "$cfg" != z3direct ]; then
    args+=(-D "opsem_opts=--horn-bmc-solver=$cfg${EXTRA_OPTS:+ $EXTRA_OPTS}")
  fi
  for entry in "${suites[@]}"; do
    name="${entry%%:*}"; dir="${entry#*:}"
    tag="$name-$cfg${TAG_SUFFIX:-}"
    work="$(mktemp -d)"          # lit's exec root is the cwd; keep it out of the trees
    ( cd "$work" && "$LIT" "${args[@]}" --xunit-xml-output "$OUT/$tag.xml" "$dir" ) \
      > "$OUT/$tag.log" 2>&1 || true
    rm -rf "$work"

    # Guard: the solver flag must reach every seahorn/sea RUN command.
    runs=$(grep -cE '^# executed command: .*/(seahorn|sea) ' "$OUT/$tag.log" || true)
    if [ "$cfg" != z3direct ]; then
      grep -q "Passing extra opsem command line args" "$OUT/$tag.log" \
        || { echo "ERROR $tag: lit did not receive opsem_opts" >&2; exit 1; }
      flagged=$(grep -E '^# executed command: .*/(seahorn|sea) ' "$OUT/$tag.log" \
                | grep -c -- "--horn-bmc-solver=$cfg" || true)
    else
      flagged=0
    fi
    # -- under pipefail a missing summary must not end the script silently
    summary=$( (grep -E '^ *(Passed|Failed|Unsupported|Expectedly Failed|Unresolved|Timed Out|Unexpectedly Passed) *:' \
              "$OUT/$tag.log" || echo "NO LIT SUMMARY") | tr -s ' ' | tr '\n' ';')
    echo "$tag | seahorn/sea commands: $runs, with solver flag: $flagged | $summary"
  done
done
