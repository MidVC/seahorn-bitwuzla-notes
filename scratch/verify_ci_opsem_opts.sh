#!/usr/bin/env bash
# Verifies the CI fix on branch fix-ci-opsem-opts (seahorn checkout must be on it):
#  1. the workflows' lit command for test/opsem, with the old key (opsem-opts)
#     and the fixed key (opsem_opts): does the memory-model flag reach seahorn?
#  2. test/opsem2 from the checkout (patched lit.cfg), with and without
#     -D opsem_opts: does the flag reach the %sea/%fpfsea commands?
# lit runs from a temp dir so it writes nothing into the trees.
# Usage: [BUILD=build] bash scratch/verify_ci_opsem_opts.sh
set -euo pipefail
URA=$(cd "$(dirname "$0")/.." && pwd)
SRC=$URA/seahorn
BUILD=${BUILD:-build}
BUILDS="${SEAHORN_BUILDS:-$HOME/builds/seahorn}"   # build trees, outside OneDrive
SEA_TEST=$BUILDS/$BUILD/run/share/seahorn/test
# -- outside OneDrive (URA/CLAUDE.md); the 2026-10-21 run is in URA/scratch/ci-fix-verify
OUT=${OUT:-$BUILDS/results/ci-fix-verify}
LIT=${LIT:-$HOME/opt/venvs/lit/bin/lit}
export PATH="$BUILDS/$BUILD/run/bin:/opt/homebrew/opt/llvm@18/bin:$PATH"
mkdir -p "$OUT"
WORK=$(mktemp -d "${TMPDIR:-/tmp}/ci-fix.XXXXXX")
trap 'rm -rf "$WORK"' EXIT

# The installed opsem lit.cfg must be the one on the branch (the fix does not touch it).
cmp -s "$SEA_TEST/opsem/lit.cfg" "$SRC/test/opsem/lit.cfg" \
  || { echo "installed test/opsem/lit.cfg differs from the checkout" >&2; exit 1; }
cp -R "$SRC/test/opsem2" "$WORK/opsem2"

# run TAG FLAG SUITE_DIR [lit args...]
run() {
  local tag=$1 flag=$2 dir=$3; shift 3
  ( cd "$WORK" && "$LIT" -a --time-tests --max-time=1200 "$@" "$dir" ) > "$OUT/$tag.log" 2>&1 || true
  local cmds flagged got summary
  cmds=$(grep -cE '^# executed command: .*/(seahorn|sea) ' "$OUT/$tag.log" || true)
  flagged=0
  [ -n "$flag" ] && flagged=$(grep -E '^# executed command: .*/(seahorn|sea) ' "$OUT/$tag.log" | grep -c -- "$flag" || true)
  got=no; grep -q 'Passing extra opsem command line args' "$OUT/$tag.log" && got=yes
  summary=$(grep -E '^ *(Passed|Failed|Unsupported|Expectedly Failed|Unresolved|Timed Out|Unexpectedly Passed) *:' \
            "$OUT/$tag.log" | tr -s ' ' | tr '\n' ';')
  printf '%-28s lit got opsem_opts: %-3s  commands: %3s  with %s: %3s | %s\n' \
    "$tag" "$got" "$cmds" "${flag:-flag}" "$flagged" "$summary"
}

run opsem-widemem-old-key      --horn-bv2-widemem       "$SEA_TEST/opsem" -D opsem-opts=--horn-bv2-widemem
run opsem-widemem-fixed        --horn-bv2-widemem       "$SEA_TEST/opsem" -D opsem_opts=--horn-bv2-widemem
run opsem-extra-widemem-fixed  --horn-bv2-extra-widemem "$SEA_TEST/opsem" -D opsem_opts=--horn-bv2-extra-widemem
run opsem2-no-opts             ""                       "$WORK/opsem2"
run opsem2-smt-z3              --horn-bmc-solver=smt-z3 "$WORK/opsem2"   -D opsem_opts=--horn-bmc-solver=smt-z3
