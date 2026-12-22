#!/usr/bin/env bash
# Plan 4.1: runs the benchmark set (bench_manifest.py) through mono BMC with
# each solver, in the parts below. Judged by bench_check.py.
#
# Usage: OUT=DIR [IDS=FILE] [LIMIT=120] [JOBS=1] [SLOW_JOBS=4] \
#          bash run_bench.sh [PART ...]
#   PART (default: prepare timed formulas models confirm repeat):
#     prepare   inputs and the front end, once per task (4 at a time)
#     timed     every solver on every task, LIMIT s each, JOBS at a time
#     formulas  smt-bw with the formula check (300 s, SLOW_JOBS at a time)
#     models    smt-bw with check-model=1 on every task smt-bw answered sat
#               in the timed runs (300 s, SLOW_JOBS at a time), with
#               --log=bw.opts to show the option reached Bitwuzla
#     confirm   smt-z3 for CONFIRM_LIMIT s (default 600) on each task only
#               smt-bw decided in the timed runs (SLOW_JOBS at a time)
#     repeat    the tasks bench_check.py --pick-repeat 50 gives, again, as
#               the timed runs
#   MANIFEST (default $SEAHORN_BUILDS/bench/manifest-svcomp26.tsv); IDS: only
#   these tasks. Results in DIR (default
#   $SEAHORN_BUILDS/results/bench-<date>-<commit>, with <commit> that of the
#   SeaHorn checkout SEAHORN_SRC, default ../seahorn next to this script).
#   The other scripts are looked for next to this one.
set -uo pipefail
S="$(cd "$(dirname "$0")" && pwd)"
BUILDS=${SEAHORN_BUILDS:-$HOME/builds/seahorn}
M=${MANIFEST:-$BUILDS/bench/manifest-svcomp26.tsv}
commit=$(git -C "${SEAHORN_SRC:-$S/../seahorn}" rev-parse --short=8 HEAD 2>/dev/null ||
         echo unknown)
OUT=${OUT:-$BUILDS/results/bench-$(date +%F)-$commit}
LIMIT=${LIMIT:-120}
JOBS=${JOBS:-1}
SLOW_JOBS=${SLOW_JOBS:-4}
ids=()
[ -n "${IDS:-}" ] && ids=(--ids "$IDS")
parts=("$@")
[ ${#parts[@]} -eq 0 ] && parts=(prepare timed formulas models confirm repeat)
CONFIRM_LIMIT=${CONFIRM_LIMIT:-600}
run() { python3 -I "$S/bench_run.py" "$@"; }
mkdir -p "$OUT"
for part in "${parts[@]}"; do
  case $part in
  prepare) run prepare "$M" "$OUT" ${ids[@]+"${ids[@]}"} > "$OUT/prepare.log" 2>&1 ;;
  timed) run solve "$M" "$OUT" ${ids[@]+"${ids[@]}"} --limit "$LIMIT" --jobs "$JOBS" \
           > "$OUT/timed.log" 2>&1 ;;
  formulas) run solve "$M" "$OUT" ${ids[@]+"${ids[@]}"} --tag formulas --solvers smt-bw \
              --limit 300 --jobs "$SLOW_JOBS" \
              --seahorn-opt=--horn-bw-check-encoding=@ENC > "$OUT/formulas.log" 2>&1 ;;
  models)
    python3 -I "$S/bench_check.py" "$M" "$OUT" ${ids[@]+"${ids[@]}"} --limit "$LIMIT" \
      --classes "$OUT/classes.txt" > /dev/null 2>&1
    awk -F'\t' '$2 == "smt-bw" && $3 == "sat" {print $1}' "$OUT/classes.txt" \
      > "$OUT/models-ids.txt"
    if [ -s "$OUT/models-ids.txt" ]; then
      run solve "$M" "$OUT" --ids "$OUT/models-ids.txt" --tag models --solvers smt-bw \
        --limit 300 --jobs "$SLOW_JOBS" \
        --seahorn-opt=--horn-bw-opt=check-model=1 --seahorn-opt=--log=bw.opts \
        > "$OUT/models.log" 2>&1
    fi ;;
  confirm)
    python3 -I "$S/bench_check.py" "$M" "$OUT" ${ids[@]+"${ids[@]}"} --limit "$LIMIT" \
      --pick-confirm 2>/dev/null | grep -v '^BENCH ' > "$OUT/confirm-ids.txt"
    if [ -s "$OUT/confirm-ids.txt" ]; then
      run solve "$M" "$OUT" --ids "$OUT/confirm-ids.txt" --tag confirm --solvers smt-z3 \
        --limit "$CONFIRM_LIMIT" --jobs "$SLOW_JOBS" > "$OUT/confirm.log" 2>&1
    fi ;;
  repeat)
    python3 -I "$S/bench_check.py" "$M" "$OUT" ${ids[@]+"${ids[@]}"} --limit "$LIMIT" \
      --pick-repeat 50 2>/dev/null | grep -v '^BENCH ' > "$OUT/repeat-ids.txt"
    if [ -s "$OUT/repeat-ids.txt" ]; then
      run solve "$M" "$OUT" --ids "$OUT/repeat-ids.txt" --tag repeat --limit "$LIMIT" \
        --jobs 1 > "$OUT/repeat.log" 2>&1
    fi ;;
  *) echo "ERROR: unknown part $part" >&2; exit 1 ;;
  esac
  echo "bench $part: done (rc $?)"
done
