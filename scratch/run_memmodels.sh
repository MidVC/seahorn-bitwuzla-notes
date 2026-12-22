#!/usr/bin/env bash
# Plan 2.1: opsem/opsem2 under each struct memory model, smt-z3 against
# smt-bw, every RUN line compared, plus the formula check on smt-bw, plus
# scratch/memmodels/vec2.ll (a struct term that does reach the solver).
# Judged by check_memmodels.py (the verify_all row memmodels).
#
# Usage: OUT=DIR bash scratch/run_memmodels.sh [SET ...]
#   SET (default: all but tracking-mem), each run with these options;
#   results in DIR/SET/
#     widemem        --horn-bv2-widemem
#     extra-widemem  --horn-bv2-extra-widemem
#     fatmem         --horn-bv2-fatmem
#     tracking-mem   --horn-bv2-tracking-mem (alone it leaves the default
#                    manager: BvOpSem2.cc:2871-2889; not a struct model, so
#                    not run by default: vec2.ll and the struct values of
#                    check_traces.py do not apply)
#     tracking       --horn-bv2-extra-widemem --horn-bv2-tracking-mem (the
#                    tracking extra-wide manager)
#   (default DIR: $SEAHORN_BUILDS/results/memmodels-<date>)
set -uo pipefail
URA="$(cd "$(dirname "$0")/.." && pwd)"
S=$URA/scratch
BUILDS=${SEAHORN_BUILDS:-$HOME/builds/seahorn}
T=$BUILDS/build/run/share/seahorn/test
BIN=$BUILDS/build/run/bin
OUT=${OUT:-$BUILDS/results/memmodels-$(date +%F-%H%M)}
sets=("$@")
[ ${#sets[@]} -eq 0 ] && sets=(widemem extra-widemem fatmem tracking)
opts_of() {
  case $1 in
    tracking) echo "--horn-bv2-extra-widemem --horn-bv2-tracking-mem" ;;
    *) echo "--horn-bv2-$1" ;;
  esac
}
mkdir -p "$OUT"
for set in "${sets[@]}"; do
  L=$OUT/$set
  opts=$(opts_of "$set")
  rm -rf "$L"
  mkdir -p "$L"
  echo "$opts" > "$L/options"
  # -- 1. lit with both solvers; 2. every RUN line rerun; 3. compared
  OUT=$L EXTRA_OPTS="$opts" TAG_SUFFIX="" \
    bash "$S/run_baseline_0.2.sh" smt-z3 smt-bw > "$L/lit.log" 2>&1
  for s in smt-z3 smt-bw; do
    python3 -I "$S/rerun_lit_tests.py" "$L/opsem-$s.log" "$T/opsem" \
      'PASS|FAIL|XFAIL|XPASS' > "$L/answers-opsem-$s.txt" 2>&1
    python3 -I "$S/rerun_lit_tests.py" "$L/opsem2-$s.log" "$L/opsem2-patched" \
      'PASS|FAIL|XFAIL|XPASS' > "$L/answers-opsem2-$s.txt" 2>&1
  done
  for suite in opsem opsem2; do
    python3 -I "$S/compare_answers.py" "$L/answers-$suite-smt-z3.txt" \
      "$L/answers-$suite-smt-bw.txt" > "$L/compare-$suite.txt" 2>&1
  done
  # -- 4. smt-bw again with the formula check, in a run of its own (the
  # -- reruns above must not write to its log)
  OUT=$L EXTRA_OPTS="$opts --horn-bw-check-encoding=$L/encoding.log" \
    TAG_SUFFIX=-checked bash "$S/run_baseline_0.2.sh" smt-bw > "$L/checked.log" 2>&1
  # -- 5. the vector example, both solvers (word splitting of $opts intended)
  for s in smt-z3 smt-bw; do
    ( cd "$(mktemp -d)" && "$BIN/seahorn" --horn-solve --horn-bmc --horn-bv2 \
        --horn-bmc-engine=mono --horn-bmc-solver=$s $opts \
        "$S/memmodels/vec2.ll" ) > "$L/vec2-$s.log" 2>&1
    echo "rc $?" >> "$L/vec2-$s.log"
  done
  echo "memmodels: $set done"
done
