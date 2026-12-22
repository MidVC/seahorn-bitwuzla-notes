#!/usr/bin/env bash
# Plan step 1.2: acceptance checks for the smt-bw / bw solver selectors.
# Since plan 1.3 (2026-10-29), smt-bw solves with Bitwuzla when it is
# compiled in.
# Adapts to the build: expected messages depend on whether Bitwuzla is
# compiled in (seahorn --version), and the Path BMC cases run only when the
# tree has Clam (--horn-bmc-smt-solver exists).
# EXPECT_BW and EXPECT_CLAM (yes or no), if set, say what the build must
# have; a build without them fails instead of passing with fewer cases.
# Usage: [BUILD=build|build-clam] [EXPECT_BW=yes|no] [EXPECT_CLAM=yes|no]
#        bash scratch/test_selector_1.2.sh
set -uo pipefail
URA=$(cd "$(dirname "$0")/.." && pwd)
BUILD=${BUILD:-build}
BUILDS="${SEAHORN_BUILDS:-$HOME/builds/seahorn}"   # build trees, outside OneDrive
BIN=$BUILDS/$BUILD/run/bin
SEAHORN=$BIN/seahorn
export PATH="$BIN:/opt/homebrew/opt/llvm@18/bin:$PATH"
MONO_IN=$URA/seahorn/test/opsem/test_ult_unsat.ll            # expected: unsat
PATH_IN=$URA/seahorn/test/bmc/test-bmc-2.false.c             # expected: sat
WORK=$(mktemp -d "${TMPDIR:-/tmp}/selector.XXXXXX")
trap 'rm -rf "$WORK"' EXIT

# Capture first: with pipefail, `seahorn ... | grep -q` fails when grep exits
# early and seahorn gets SIGPIPE.
VERSION=$("$SEAHORN" --version); HELP=$("$SEAHORN" --help-hidden)
has_bw=no;   grep -q 'Bitwuzla version' <<<"$VERSION" && has_bw=yes
has_clam=no; grep -q -- '--horn-bmc-smt-solver=' <<<"$HELP" && has_clam=yes
echo "build=$BUILD  bitwuzla=$has_bw  clam=$has_clam"

fails=0
for want in "BW:${EXPECT_BW:-}:$has_bw" "CLAM:${EXPECT_CLAM:-}:$has_clam"; do
  IFS=: read -r what expect got <<<"$want"
  if [ -n "$expect" ] && [ "$expect" != "$got" ]; then
    echo "FAIL build has $what=$got, expected $what=$expect"
    fails=$((fails+1))
  fi
done
# check NAME EXPECT_EXIT(0|nonzero) PATTERN -- command...
check() {
  local name=$1 want=$2 pattern=$3; shift 4
  local out rc verdict=PASS
  out=$(cd "$WORK" && "$@" 2>&1); rc=$?
  if [ "$want" = 0 ] && [ $rc -ne 0 ]; then verdict=FAIL; fi
  if [ "$want" = nonzero ] && [ $rc -eq 0 ]; then verdict=FAIL; fi
  grep -qE -- "$pattern" <<<"$out" || verdict=FAIL
  [ $verdict = FAIL ] && { fails=$((fails+1)); printf '%s\n' "$out" | tail -5 | sed 's/^/    | /'; }
  printf '%-4s %-34s exit=%-3d %s\n' "$verdict" "$name" "$rc" \
    "$(grep -E -- "$pattern" <<<"$out" | head -1 | sed 's/^ *//' | cut -c1-90)"
}
# The values listed under one option in --help-hidden.
option_values() { sed -n "/^ *--$1=/,/^ *--[a-z]/p" <<<"$HELP"; }

mono() { "$SEAHORN" --horn-bmc --horn-bv2=true --horn-solve "$@" "$MONO_IN"; }

check "help lists smt-bw"            0 '=smt-bw .*Bitwuzla' -- option_values horn-bmc-solver
check "mono default (direct z3)"     0 '^unsat$'            -- mono
check "mono smt-z3"                  0 '^unsat$'            -- mono --horn-bmc-solver=smt-z3
check "mono smt-y2 (control)"        nonzero 'No yices2'    -- mono --horn-bmc-solver=smt-y2
if [ $has_bw = yes ]; then
  check "mono smt-bw"                0 '^unsat$'            -- mono --horn-bmc-solver=smt-bw
  check "mono smt-bw uses Bitwuzla"  0 'bmc using Bitwuzla' -- mono --horn-bmc-solver=smt-bw --log=bmc
else
  check "mono smt-bw"                nonzero 'No Bitwuzla found. Compile SeaHorn with BITWUZLA_HOME' -- mono --horn-bmc-solver=smt-bw
fi

if [ $has_clam = yes ]; then
  pbmc() { sea bpf -O0 --horn-bmc-crab=false --bmc=path --horn-bmc-muc=assume \
             --bound=10 --inline --horn-stats "$@" "$PATH_IN"; }
  check "help lists bw"              0 '=bw .*Bitwuzla'     -- option_values horn-bmc-smt-solver
  check "path z3"                    0 '^sat$'              -- pbmc --horn-bmc-smt-solver=z3
  if [ $has_bw = yes ]; then
    check "path bw"                  nonzero 'Path bmc does not support Bitwuzla yet' -- pbmc --horn-bmc-smt-solver=bw
  else
    check "path bw"                  nonzero 'Compile with BITWUZLA_HOME option' -- pbmc --horn-bmc-smt-solver=bw
  fi
fi

[ $fails -eq 0 ] && echo "ALL PASS" || { echo "$fails FAILED"; exit 1; }
