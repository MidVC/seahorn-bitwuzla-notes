#!/usr/bin/env bash
# Interpolants (plan 3.4): SeaHorn's own tests with --log=bmc_itp on smt-bw,
# each sequence checked by Z3 on its full partitions; and hand runs. Judged
# by check_itp.py (the verify_all row itp).
#
# Usage: OUT=DIR bash scratch/run_itp.sh [PART ...]
#   PART (default: lit hand), results in DIR/PART or below:
#     lit   opsem/opsem2 with smt-bw and --log=bmc_itp (DIR/bw); every RUN
#           line rerun with --horn-bmc-check-itp=DIR/bw/check/TEST#k and its
#           output kept (DIR/bw/out/SUITE); its answers compared with the
#           default smt-bw run's. The default answers come from DEFAULT=DIR2
#           if it has them (verify_all passes the options row's), else they
#           are made in DIR/default
#     hand  scratch/mwe/itp.c (safe; a bound that interpolants generalize)
#           with smt-bw, smt-z3 and z3, without --log=bmc_itp, and with
#           interpolants-algo=pudlak; scratch/mwe/inc.c (sat); opsem's
#           muchang.gstr.ll, where Bitwuzla refuses (lemmas with fresh
#           variables); scratch/mwe/cores_slow.c with --horn-bmc-itp-timeout=1
#           (the check with interpolants on runs out; the answer stays), with
#           --horn-bmc-solver-timeout=2 (the smaller limit applies), and with
#           no limit, killed after 10 s (the answer was printed first); itp.c
#           with a check file that already has a line (appended to); opsem's
#           calloc.02.ll RUN 1, which answers unknown (none asked for); and
#           itp.c under local search alone (unknown: it does not prove
#           unsat, so no interpolants are asked for) (DIR/hand)
#   (default DIR: $SEAHORN_BUILDS/results/itp-<date>)
# The lit runs use 4 workers (LIT_JOBS), and scratch/memguard.sh watches the
# whole run (DIR/memguard.log; check_itp.py fails on any kill).
set -uo pipefail
URA="$(cd "$(dirname "$0")/.." && pwd)"
S=$URA/scratch
BUILDS=${SEAHORN_BUILDS:-$HOME/builds/seahorn}
BUILD=${BUILD:-build}  # the build tree under $BUILDS
T=$BUILDS/$BUILD/run/share/seahorn/test
BIN=$BUILDS/$BUILD/run/bin
OUT=${OUT:-$BUILDS/results/itp-$(date +%F-%H%M)}
M=$S/mwe
parts=("$@")
[ ${#parts[@]} -eq 0 ] && parts=(lit hand)

rerun() { # DIR SOLVER EXTRA: every RUN line of both suites, with its answer
  # and its output
  local L=$1 s=$2 extra=$3
  EXTRA_OPTS="$extra" SAVE_OUTPUT="$L/out/opsem" python3 -I "$S/rerun_lit_tests.py" \
    "$L/opsem-$s.log" "$T/opsem" 'PASS|FAIL|XFAIL|XPASS' > "$L/answers-opsem-$s.txt" 2>&1
  EXTRA_OPTS="$extra" SAVE_OUTPUT="$L/out/opsem2" python3 -I "$S/rerun_lit_tests.py" \
    "$L/opsem2-$s.log" "$L/opsem2-patched" 'PASS|FAIL|XFAIL|XPASS' \
    > "$L/answers-opsem2-$s.txt" 2>&1
}
sea_run() { # NAME FILE ARGS...: sea bpf on FILE in a fresh directory, output
  # to DIR/hand/NAME.log; killed with its seahorn after KILL_S seconds
  # (default 300; then exit 124)
  local name=$1 file=$2
  shift 2
  killed_run "$name" sea bpf -m64 --bmc=opsem "$@" "$file"
}
seabmc_run() { # NAME FILE ARGS...: as sea_run, but seahorn on an opsem .ll
  # with lit's %seabmc options (without --log=opsem)
  local name=$1 file=$2
  shift 2
  killed_run "$name" seahorn --horn-bmc-engine=mono --horn-bmc \
    --horn-shadow-mem-alloc-is-def --horn-bv2=true --keep-shadows=true \
    --horn-solve "$@" "$file"
}
killed_run() { # NAME CMD...: CMD in a fresh directory, output to
  # DIR/hand/NAME.log; killed with its children after KILL_S seconds
  local name=$1
  shift
  ( cd "$(mktemp -d)" && PATH="$BIN:$PATH" python3 -I -c '
import os, signal, subprocess, sys
t = int(sys.argv[1])
p = subprocess.Popen(sys.argv[2:], start_new_session=True)
try:
    rc = p.wait(timeout=t)
except subprocess.TimeoutExpired:
    os.killpg(p.pid, signal.SIGKILL)
    p.wait()
    print(f"TIMEOUT after {t} s", flush=True)
    rc = 124
sys.exit(rc)' "${KILL_S:-300}" "$@" ) > "$L/$name.log" 2>&1
  echo "rc $?" >> "$L/$name.log"
}

mkdir -p "$OUT"
export LIT_JOBS=${LIT_JOBS:-4}
rm -f "$OUT/memguard.log"
bash "$S/memguard.sh" "$OUT/memguard.log" &
guard=$!
trap 'kill $guard 2>/dev/null' EXIT
for part in "${parts[@]}"; do
  case $part in
  lit)
    D=${DEFAULT:-}
    if [ -z "$D" ] || [ ! -f "$D/answers-opsem-smt-bw.txt" ]; then
      D=$OUT/default
      rm -rf "$D"; mkdir -p "$D"
      OUT=$D bash "$S/run_baseline_0.2.sh" smt-bw > "$D/lit.log" 2>&1
      python3 -I "$S/rerun_lit_tests.py" "$D/opsem-smt-bw.log" "$T/opsem" \
        'PASS|FAIL|XFAIL|XPASS' > "$D/answers-opsem-smt-bw.txt" 2>&1
      python3 -I "$S/rerun_lit_tests.py" "$D/opsem2-smt-bw.log" "$D/opsem2-patched" \
        'PASS|FAIL|XFAIL|XPASS' > "$D/answers-opsem2-smt-bw.txt" 2>&1
    fi
    echo "$D" > "$OUT/default-dir"
    L=$OUT/bw
    rm -rf "$L"; mkdir -p "$L/check"
    OUT=$L EXTRA_OPTS="--log=bmc_itp" bash "$S/run_baseline_0.2.sh" smt-bw > "$L/lit.log" 2>&1
    rerun "$L" smt-bw "--horn-bmc-check-itp=$L/check/{log}"
    for suite in opsem opsem2; do
      python3 -I "$S/compare_answers.py" "$D/answers-$suite-smt-bw.txt" \
        "$L/answers-$suite-smt-bw.txt" > "$L/compare-$suite.txt" 2>&1
    done
    echo "itp lit: smt-bw done" ;;
  hand)
    L=$OUT/hand
    rm -rf "$L"; mkdir -p "$L"
    ITP=(--log=bmc_itp)
    for s in smt-bw smt-z3 z3; do
      sea_run "itp-$s" "$M/itp.c" --horn-bmc-solver=$s "${ITP[@]}" \
        --horn-bmc-check-itp="$L/itp-$s.check"
    done
    # -- none without --log=bmc_itp, and none for sat
    sea_run "itp-nolog" "$M/itp.c" --horn-bmc-solver=smt-bw \
      --horn-bmc-check-itp="$L/itp-nolog.check"
    sea_run "inc-sat" "$M/inc.c" --horn-bmc-solver=smt-bw "${ITP[@]}" \
      --horn-bmc-check-itp="$L/inc-sat.check"
    # -- Bitwuzla's other algorithm, through --horn-bw-opt
    sea_run "itp-pudlak" "$M/itp.c" --horn-bmc-solver=smt-bw "${ITP[@]}" \
      --horn-bw-opt=interpolants-algo=pudlak --horn-bmc-check-itp="$L/itp-pudlak.check"
    # -- safe failure: Bitwuzla refuses (lemmas with fresh variables)
    seabmc_run "gstr-refused" "$T/opsem/muchang.gstr.ll" --horn-bmc-solver=smt-bw \
      "${ITP[@]}" --horn-bmc-check-itp="$L/gstr-refused.check"
    # -- the check with interpolants on cannot finish: with a limit (its own,
    # -- or the solver's when smaller), none and the answer stays; with none,
    # -- killed, the answer was printed first
    sea_run "slow" "$M/cores_slow.c" --horn-bmc-solver=smt-bw "${ITP[@]}" \
      --horn-bmc-itp-timeout=1 --horn-bmc-check-itp="$L/slow.check"
    sea_run "slow-solver" "$M/cores_slow.c" --horn-bmc-solver=smt-bw "${ITP[@]}" \
      --horn-bmc-solver-timeout=2 --horn-bmc-check-itp="$L/slow-solver.check"
    KILL_S=10 sea_run "slow-killed" "$M/cores_slow.c" --horn-bmc-solver=smt-bw \
      "${ITP[@]}" --horn-bmc-itp-timeout=0 --horn-bmc-check-itp="$L/slow-killed.check"
    # -- the check file is appended to; none after unknown; none under local
    # -- search alone
    echo "earlier line" > "$L/itp-append.check"
    sea_run "itp-append" "$M/itp.c" --horn-bmc-solver=smt-bw "${ITP[@]}" \
      --horn-bmc-check-itp="$L/itp-append.check"
    seabmc_run "calloc-unknown" "$T/opsem/calloc.02.ll" --horn-bmc-solver=smt-bw \
      "${ITP[@]}" --horn-bmc-check-itp="$L/calloc-unknown.check"
    sea_run "itp-prop" "$M/itp.c" --horn-bmc-solver=smt-bw "${ITP[@]}" \
      --horn-bw-opt=bv-solver=prop --horn-bmc-check-itp="$L/itp-prop.check"
    echo "itp hand: done" ;;
  *) echo "ERROR: unknown part $part" >&2; exit 1 ;;
  esac
done
