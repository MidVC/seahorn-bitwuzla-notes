#!/usr/bin/env bash
# Plan step 0.3: test/bmc baseline on the WITH_CLAM build. Every test/bmc file
# runs mono BMC and Path BMC (--bmc=path), and Path BMC is a stub without Clam.
#
# Usage: bash scratch/run_bmc_baseline_0.3.sh [CONFIG ...]
#   default configs: default smt-z3   (y2 needs a build with Yices 2.6.x)
#   BUILD=build bash ...   # run against another build tree
#   OUT=scratch/baseline-1.2 bash ...   # keep the 0.3 results intact
#
# Configs (extra flags appended after `sea bpf` in every RUN line):
#   default  none: mono uses the direct Z3 engine, Path BMC uses solver::Solver/Z3
#   smt-z3   mono through the generic solver::Solver route with Z3
#   y2       mono and Path BMC both through Yices2
#   bw       (after Phase 2.4) mono and Path BMC both through Bitwuzla
#
# test/bmc has no lit.cfg of its own; it uses test/lit.cfg, which takes no
# parameters. We run a copy ($OUT/suite) whose lit.cfg
# maps `%sea bpf` to `sea bpf <sea_extra>`. The SeaHorn tree is not modified.
set -euo pipefail

URA="$(cd "$(dirname "$0")/.." && pwd)"
BUILD="${BUILD:-build-clam}"
BUILDS="${SEAHORN_BUILDS:-$HOME/builds/seahorn}"   # build trees, outside OneDrive
SEA_TEST="$BUILDS/$BUILD/run/share/seahorn/test"
# -- outside OneDrive (URA/CLAUDE.md); the 0.3 baseline is in URA/scratch/baseline-0.3
OUT="${OUT:-$BUILDS/results/baseline-0.3/$BUILD}"
LIT="${LIT:-$HOME/opt/venvs/lit/bin/lit}"
export PATH="$BUILDS/$BUILD/run/bin:/opt/homebrew/opt/llvm@18/bin:$PATH"

flags_for() {
  case "$1" in
    default) echo "" ;;
    smt-z3)  echo "--horn-bmc-solver=smt-z3" ;;
    y2)      echo "--horn-bmc-solver=smt-y2 --horn-bmc-smt-solver=y2" ;;
    bw)      echo "--horn-bmc-solver=smt-bw --horn-bmc-smt-solver=bw" ;;
    *) echo "unknown config $1" >&2; exit 2 ;;
  esac
}

configs=("$@")
[ ${#configs[@]} -eq 0 ] && configs=(default smt-z3)

mkdir -p "$OUT"
if [ ! -f "$OUT/suite/lit.cfg" ]; then
  mkdir -p "$OUT/suite"
  cp "$SEA_TEST/lit.cfg" "$OUT/suite/lit.cfg"
  cp -R "$SEA_TEST/bmc" "$OUT/suite/bmc"
  python3 - "$OUT/suite/lit.cfg" <<'EOF'
import sys
p = sys.argv[1]; s = open(p).read()
old = "config.substitutions.append(('%sea', sea_cmd))"
assert old in s
new = ("sea_extra = lit_config.params.get('sea_extra', '')\n"
       "config.substitutions.append(('%sea bpf', sea_cmd + ' bpf ' + sea_extra))\n"
       + old)
open(p, "w").write(s.replace(old, new, 1))
EOF
fi

for cfg in "${configs[@]}"; do
  extra="$(flags_for "$cfg")"
  args=(-a --time-tests --max-time=1200)
  [ -n "$extra" ] && args+=(-D "sea_extra=$extra")
  tag="bmc-$cfg"
  work="$(mktemp -d)"            # lit's exec root is the cwd; keep it out of the trees
  ( cd "$work" && "$LIT" "${args[@]}" --xunit-xml-output "$OUT/$tag.xml" "$OUT/suite/bmc" ) \
    > "$OUT/$tag.log" 2>&1 || true
  rm -rf "$work"

  # Guard: every flag must reach every executed `sea bpf` command.
  runs=$(grep -cE '^# executed command: .*/sea bpf ' "$OUT/$tag.log" || true)
  flagged=$runs
  for f in $extra; do
    n=$(grep -E '^# executed command: .*/sea bpf ' "$OUT/$tag.log" | grep -c -- "$f" || true)
    [ "$n" -lt "$flagged" ] && flagged=$n
  done
  if [ -n "$extra" ] && [ "$flagged" -ne "$runs" ]; then
    echo "ERROR $tag: flags reached only $flagged of $runs sea commands" >&2; exit 1
  fi
  summary=$(grep -E '^ *(Passed|Failed|Unsupported|Expectedly Failed|Unresolved|Timed Out|Unexpectedly Passed) *:' \
            "$OUT/$tag.log" | tr -s ' ' | tr '\n' ';')
  echo "$tag | sea bpf commands: $runs, with all flags: $([ -n "$extra" ] && echo "$flagged" || echo n/a) | $summary"
done
