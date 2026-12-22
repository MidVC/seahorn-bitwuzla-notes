#!/usr/bin/env bash
# Local search (plan 3.2): SeaHorn's own tests under two configurations,
# hand runs that show local search's unknown is never reported as safe, the
# examples' counterexamples, and random programs under local search alone.
# Judged by check_localsearch.py (the verify_all row localsearch).
#
# Usage: OUT=DIR bash scratch/run_localsearch.sh [PART ...]
#   PART (default: lit hand traces random), results in DIR/PART or below:
#     lit     opsem/opsem2 with smt-bw under P and Q (DIR/P, DIR/Q; the
#             options are in DIR/X/options); every RUN line is rerun for its
#             answer, opsem2's with its report lines. The default answers
#             (smt-z3 and smt-bw) come from DEFAULT=DIR2 if it has them
#             (verify_all passes the options row's), else they are made in
#             DIR/default
#     hand    scratch/localsearch/prime_safe.c (safe: 65521 is prime) and
#             prime_safe_assert.c (the same, with opsem's report lines):
#             mono BMC with and without P, --cex, the vacuity checks on
#             smt-bw, --log=bw.opts, and time limits (DIR/hand)
#     traces  check_traces.py with P on the smt-bw runs, unknown counted
#             (DIR/traces, DIR/traces.log)
#     random  random_programs.py under P: $RANDOM_N (default 300) programs,
#             seed localsearch, smt-bw only (DIR/random, DIR/random.log)
#   (default DIR: $SEAHORN_BUILDS/results/localsearch-<date>)
# P: --horn-bw-opt=bv-solver=prop (local search alone)
# Q: --horn-bw-opt=bv-solver=preprop, prop-nprops=1, prop-nupdates=1 (local
#    search gives up after at most one move, so bit-blasting nearly always
#    decides: preprop's fallback)
set -uo pipefail
URA="$(cd "$(dirname "$0")/.." && pwd)"
S=$URA/scratch
BUILDS=${SEAHORN_BUILDS:-$HOME/builds/seahorn}
T=$BUILDS/build/run/share/seahorn/test
BIN=$BUILDS/build/run/bin
OUT=${OUT:-$BUILDS/results/localsearch-$(date +%F-%H%M)}
H=$S/localsearch
parts=("$@")
[ ${#parts[@]} -eq 0 ] && parts=(lit hand traces random)

P_OPTS="--horn-bw-opt=bv-solver=prop"
Q_OPTS="--horn-bw-opt=bv-solver=preprop --horn-bw-opt=prop-nprops=1 --horn-bw-opt=prop-nupdates=1"
opts_of() { case $1 in P) echo "$P_OPTS" ;; Q) echo "$Q_OPTS" ;; esac; }

rerun() { # DIR SOLVER: every RUN line of both suites, with its answer
  local L=$1 s=$2
  python3 -I "$S/rerun_lit_tests.py" "$L/opsem-$s.log" "$T/opsem" \
    'PASS|FAIL|XFAIL|XPASS' > "$L/answers-opsem-$s.txt" 2>&1
  REPORTS=1 python3 -I "$S/rerun_lit_tests.py" "$L/opsem2-$s.log" \
    "$L/opsem2-patched" 'PASS|FAIL|XFAIL|XPASS' > "$L/answers-opsem2-$s.txt" 2>&1
}
sea_run() { # LOG FILE ARGS...: sea bpf on FILE, in a fresh directory, with
  # its wall-clock time; killed with its seahorn after 300 s (a lost budget
  # would otherwise never end; killing sea alone leaves seahorn running:
  # fresh review of plan 3.2)
  local log=$1 file=$2
  shift 2
  ( cd "$(mktemp -d)" && PATH="$BIN:$PATH" python3 -I -c '
import os, signal, subprocess, sys, time
t = time.time()
p = subprocess.Popen(sys.argv[1:], start_new_session=True)
try:
    rc = p.wait(timeout=300)
except subprocess.TimeoutExpired:
    os.killpg(p.pid, signal.SIGKILL)
    p.wait()
    print("TIMEOUT after 300 s", flush=True)
    rc = 124
print(f"wall {time.time() - t:.2f}", flush=True)
sys.exit(rc)' sea bpf -m64 --bmc=opsem "$@" "$file" ) > "$log" 2>&1
  echo "rc $?" >> "$log"
}

mkdir -p "$OUT"
for part in "${parts[@]}"; do
  case $part in
  lit)
    D=${DEFAULT:-}
    if [ -z "$D" ] || [ ! -f "$D/answers-opsem-smt-z3.txt" ]; then
      D=$OUT/default
      rm -rf "$D"; mkdir -p "$D"
      OUT=$D bash "$S/run_baseline_0.2.sh" smt-z3 smt-bw > "$D/lit.log" 2>&1
      rerun "$D" smt-z3
      rerun "$D" smt-bw
    fi
    echo "$D" > "$OUT/default-dir"
    for c in P Q; do
      L=$OUT/$c
      rm -rf "$L"; mkdir -p "$L"
      opts=$(opts_of $c)
      echo "$opts" > "$L/options"
      OUT=$L EXTRA_OPTS="$opts" bash "$S/run_baseline_0.2.sh" smt-bw > "$L/lit.log" 2>&1
      rerun "$L" smt-bw
      for suite in opsem opsem2; do
        python3 -I "$S/compare_answers.py" "$D/answers-$suite-smt-z3.txt" \
          "$L/answers-$suite-smt-bw.txt" > "$L/compare-$suite.txt" 2>&1
      done
      echo "localsearch lit: $c done"
    done ;;
  hand)
    L=$OUT/hand
    rm -rf "$L"; mkdir -p "$L"
    BW=(--horn-bmc-solver=smt-bw)
    # -- word splitting of P_OPTS intended
    sea_run "$L/safe-default.log" "$H/prime_safe.c" "${BW[@]}"
    sea_run "$L/safe-P.log" "$H/prime_safe.c" "${BW[@]}" $P_OPTS \
      --log=bw.opts:cex --cex="$L/safe-P.harness.ll"
    VAC=(--horn-bv2-vacuity-check=all --horn-bv2-vacuity-solver=smt-bw)
    sea_run "$L/vac-default.log" "$H/prime_safe_assert.c" "${BW[@]}" "${VAC[@]}"
    sea_run "$L/vac-P.log" "$H/prime_safe_assert.c" "${BW[@]}" "${VAC[@]}" \
      $P_OPTS --log=bw.opts
    # -- time limits: local search alone, and with both limits set to 0
    sea_run "$L/time-P.log" "$H/prime_safe.c" "${BW[@]}" $P_OPTS \
      --horn-bmc-solver-timeout=5 --horn-stats --log=bw.opts
    sea_run "$L/time-P0.log" "$H/prime_safe.c" "${BW[@]}" $P_OPTS \
      --horn-bw-opt=prop-nprops=0 --horn-bw-opt=prop-nupdates=0 \
      --horn-bmc-solver-timeout=5 --horn-stats --log=bw.opts
    # -- a bug local search finds, with its harness (mono BMC writes the
    # -- harness only with --log=cex: early review of plan 3.2; sea keeps
    # -- only its last --log, so the two logs are one, split at the colon)
    sea_run "$L/bug-P.log" "$S/mwe/localsearch.c" "${BW[@]}" $P_OPTS \
      --log=bw.opts:cex --cex="$L/bug-P.harness.ll"
    echo "localsearch hand: done" ;;
  traces)
    BW_OPTS="$P_OPTS --log=bw.opts" UNKNOWN_OK=1 \
      python3 -I "$S/check_traces.py" "$OUT/traces" > "$OUT/traces.log" 2>&1
    echo "rc $?" >> "$OUT/traces.log"
    echo "localsearch traces: done" ;;
  random)
    SOLVERS=smt-bw BW_OPTS="$P_OPTS --log=bw.opts" UNKNOWN_MAX_PCT=100 \
      python3 -I "$S/random_programs.py" "${RANDOM_N:-300}" localsearch \
      "$OUT/random" > "$OUT/random.log" 2>&1
    echo "rc $?" >> "$OUT/random.log"
    echo "localsearch random: done" ;;
  *) echo "ERROR: unknown part $part" >&2; exit 1 ;;
  esac
done
