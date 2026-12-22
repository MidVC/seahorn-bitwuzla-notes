#!/usr/bin/env bash
# Plan 2.3: opsem's vacuity/assertion checks on each vacuity solver
# (--horn-bv2-vacuity-solver=z3|smt-z3|smt-bw), judged by check_vacuity.py
# (the verify_all row vacuity). The BMC solver is smt-bw throughout, except
# in default/ (both).
#
# Usage: OUT=DIR bash scratch/run_vacuity.sh [PART ...]
#   PART (default: all of them):
#     lit      U2/U3: for MODE in all, inc (--horn-bv2-vacuity-check-inc) and
#              VS in z3, smt-z3, smt-bw: lit on opsem2 (whose lit.cfg turns
#              the check on) and on opsem (--horn-bv2-vacuity-check=all
#              added), then every RUN line rerun with its report lines
#              (rerun_lit_tests.py, REPORTS=1); in DIR/MODE-VS/
#     default  U1: opsem2 with no vacuity-solver option, BMC solvers smt-bw
#              and smt-z3; in DIR/default/ (compared with BASELINE, a
#              directory with answers-opsem2-SOLVER.txt from the binary
#              before the change, by check_vacuity.py)
#     checked  U5: the smt-bw runs again (MODE all and inc) with the formula
#              check, and once with VS z3 (the count without the vacuity
#              solver's formulas); in DIR/checked-MODE-VS/
#     hand     U6: scratch/vacuity/*.ll, each EXPECT line in both modes
#              (EXPECT [OPTIONS] VS => LINES; VS "default" passes no
#              vacuity solver), with --log=opsem.dump.incassert: the formula
#              of each unknown check is appended to the log; in DIR/hand/
#     clam     U6: smt-bw in build-clam (no Bitwuzla), if it was built from
#              the same commit: DIR/hand/clam.log (the verify_all clam row)
#     random   U4: random_programs.py with VACUITY=1, N programs (default
#              300), seed "vacuity", 300 s per run; in DIR/random/
#   (default DIR: $SEAHORN_BUILDS/results/vacuity-<date>)
# QUICK=1 (planted bugs, mutate_bitwuzla.py's vacuity mode): lit and default
# run opsem2 only, and rerun only its tests with assertions (verifier_assert*)
set -uo pipefail
URA="$(cd "$(dirname "$0")/.." && pwd)"
S=$URA/scratch
BUILDS=${SEAHORN_BUILDS:-$HOME/builds/seahorn}
T=$BUILDS/build/run/share/seahorn/test
BIN=$BUILDS/build/run/bin
OUT=${OUT:-$BUILDS/results/vacuity-$(date +%F-%H%M)}
N=${N:-300}
parts=("$@")
# -- clam after hand (hand remakes DIR/hand): without clam.log the checker
# -- fails, and verify_all's vacuity row runs the default parts
[ ${#parts[@]} -eq 0 ] && parts=(lit default checked hand clam random)
mkdir -p "$OUT"
mode_opt() { [ "$1" = inc ] && echo "--horn-bv2-vacuity-check-inc"; }
ONLY=""
[ "${QUICK:-}" = 1 ] && ONLY='^verifier_assert'

# -- lit on one suite, then its RUN lines rerun with their report lines
lit_and_rerun() {  # DIR SUITE OPTS SOLVER...
  local L=$1 suite=$2 opts=$3; shift 3
  SUITES=$suite OUT=$L EXTRA_OPTS="$opts" TAG_SUFFIX="" \
    bash "$S/run_baseline_0.2.sh" "$@" >> "$L/lit.log" 2>&1
  local dir=$T/opsem
  [ "$suite" = opsem2 ] && dir=$L/opsem2-patched
  for s in "$@"; do
    ONLY_TESTS=$ONLY REPORTS=1 python3 -I "$S/rerun_lit_tests.py" "$L/$suite-$s.log" "$dir" \
      'PASS|FAIL|XFAIL|XPASS' > "$L/answers-$suite-$s.txt" 2>&1
  done
}

for part in "${parts[@]}"; do
  case $part in
  lit)
    for mode in all inc; do
      for vs in z3 smt-z3 smt-bw; do
        L=$OUT/$mode-$vs
        rm -rf "$L"; mkdir -p "$L"
        opts="--horn-bv2-vacuity-solver=$vs $(mode_opt $mode)"
        echo "$opts" > "$L/options"
        # -- opsem2's lit.cfg already passes --horn-bv2-vacuity-check=all
        # -- (a second one would be refused by LLVM's option parser)
        lit_and_rerun "$L" opsem2 "$opts" smt-bw
        [ "${QUICK:-}" = 1 ] || \
          lit_and_rerun "$L" opsem "$opts --horn-bv2-vacuity-check=all" smt-bw
        echo "vacuity lit: $mode-$vs done"
      done
    done ;;
  default)
    L=$OUT/default
    rm -rf "$L"; mkdir -p "$L"
    lit_and_rerun "$L" opsem2 "" smt-bw smt-z3
    echo "vacuity default: done" ;;
  checked)
    for mv in all-smt-bw inc-smt-bw all-z3; do
      mode=${mv%%-*}; vs=${mv#*-}
      L=$OUT/checked-$mv
      rm -rf "$L"; mkdir -p "$L"
      opts="--horn-bv2-vacuity-solver=$vs $(mode_opt $mode) --horn-bw-check-encoding=$L/encoding.log"
      echo "$opts" > "$L/options"
      SUITES=opsem2 OUT=$L EXTRA_OPTS="$opts" TAG_SUFFIX="" \
        bash "$S/run_baseline_0.2.sh" smt-bw >> "$L/lit.log" 2>&1
      SUITES=opsem OUT=$L EXTRA_OPTS="$opts --horn-bv2-vacuity-check=all" TAG_SUFFIX="" \
        bash "$S/run_baseline_0.2.sh" smt-bw >> "$L/lit.log" 2>&1
      echo "vacuity checked: $mv done"
    done ;;
  hand)
    L=$OUT/hand
    rm -rf "$L"; mkdir -p "$L"
    for f in "$S"/vacuity/*.ll; do
      k=0
      while IFS= read -r line; do
        k=$((k + 1))
        spec=${line#; EXPECT }
        lhs=${spec%% => *}
        vs=${lhs##* }
        opts=${lhs% "$vs"}
        [ "$opts" = "$lhs" ] && opts=""
        for mode in all inc; do
          log=$L/$(basename "$f" .ll)-$k-$mode.log
          { echo "# file: $f"; echo "# expect: $line"; echo "# mode: $mode"; } > "$log"
          vopt="--horn-bv2-vacuity-solver=$vs"
          [ "$vs" = default ] && vopt=""
          # -- word splitting of $opts and $vopt intended
          ( cd "$(mktemp -d)" && { "$BIN/seahorn" --horn-solve --horn-bmc --horn-bv2 \
              --horn-bmc-engine=mono --horn-bmc-solver=smt-bw \
              --horn-bv2-vacuity-check=all $(mode_opt $mode) $vopt \
              --log=opsem.dump.incassert $opts "$f"; echo "rc $?"
              for d in incassert.*.smt2; do
                [ -f "$d" ] && { echo "# dump $d"; cat "$d"; }
              done; } ) >> "$log" 2>&1
        done
      done < <(grep '^; EXPECT ' "$f")
    done
    echo "vacuity hand: done" ;;
  clam)
    # -- U6: smt-bw where Bitwuzla is not compiled in, if build-clam is current
    L=$OUT/hand
    mkdir -p "$L"
    CB=$BUILDS/build-clam/run/bin/seahorn
    want=$(git -C "$URA/seahorn" rev-parse --short=8 HEAD 2>/dev/null)
    if [ -x "$CB" ] && "$CB" --version 2>&1 | grep -q -- "-$want"; then
      ( cd "$(mktemp -d)" && "$CB" --horn-solve --horn-bmc --horn-bv2 \
          --horn-bmc-engine=mono --horn-bmc-solver=smt-z3 \
          --horn-bv2-vacuity-check=all --horn-bv2-vacuity-solver=smt-bw \
          "$S/vacuity/calloc_assert.ll" ) > "$L/clam.log" 2>&1
      echo "rc $?" >> "$L/clam.log"
    else
      echo "build-clam is not at $want: not run" > "$L/clam.log"
    fi
    echo "vacuity clam: done" ;;
  random)
    rm -rf "$OUT/random"
    VACUITY=1 TIMEOUT=${TIMEOUT:-300} python3 -I "$S/random_programs.py" "$N" vacuity \
      "$OUT/random" > "$OUT/random.log" 2>&1
    echo "vacuity random: rc $?" ;;
  *) echo "unknown part $part" >&2; exit 1 ;;
  esac
done
