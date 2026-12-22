#!/usr/bin/env bash
# Cores of assertions (plan 3.3): SeaHorn's own tests with --log=bmc_core on
# smt-bw, each core checked by Z3 alone; the direct Z3 engine's cores on the
# same RUN lines; and hand runs. Judged by check_cores.py (the verify_all row
# cores).
#
# Usage: OUT=DIR bash scratch/run_cores.sh [PART ...]
#   PART (default: lit hand), results in DIR/PART or below:
#     lit   opsem/opsem2 with smt-bw and --log=bmc_core (DIR/bw); every RUN
#           line rerun with --horn-bmc-check-core=DIR/bw/check/TEST#k and its
#           output kept (DIR/bw/out/SUITE); its answers compared with the
#           default smt-bw run's. The default answers come from DEFAULT=DIR2
#           if it has them (verify_all passes the options row's), else they
#           are made in DIR/default. Then the direct Z3 engine (z3direct)
#           on the same tests, every RUN line rerun with --log=bmc_core and
#           its output kept (DIR/z3/out/SUITE), for the size of its cores
#     hand  scratch/mwe/cores.c (safe; one assume it does not need) with
#           smt-bw, smt-z3 and z3, without --log=bmc_core, and under local
#           search alone (bv-solver=prop: the check with cores on is
#           unknown); scratch/mwe/inc.c (sat) and inc_safe.c;
#           scratch/mwe/cores_slow.c with --horn-bmc-core-timeout=2 (no
#           core, the answer stays) and with no limit, killed after 10 s
#           (the answer was printed before the core's check); opsem's
#           memset.symbolic.unaligned.unsat.ll, whose core has a constraint
#           too large to print as a tree: smt-bw (RUN 1), the direct z3
#           engine (RUN 2), and the direct z3 engine on RUN 1 killed after
#           60 s in its core (the answer, after about 10 s, was printed
#           first; its core takes about 387 s); cores_slow.c with
#           --horn-bmc-solver-timeout=2 (that smaller limit applies to the
#           core's check); cores.c with a check file that already has a line
#           (appended to); opsem's calloc.02.ll RUN 1, which answers unknown
#           (no core asked for) (DIR/hand)
#   (default DIR: $SEAHORN_BUILDS/results/cores-<date>)
# The lit runs use 4 workers (LIT_JOBS), and scratch/memguard.sh watches the
# whole run (DIR/memguard.log; check_cores.py fails on any kill): on
# 2026-12-16, before cores too large to print were left out, three RUN lines
# grew without bound and took 70+ GB together.
set -uo pipefail
URA="$(cd "$(dirname "$0")/.." && pwd)"
S=$URA/scratch
BUILDS=${SEAHORN_BUILDS:-$HOME/builds/seahorn}
T=$BUILDS/build/run/share/seahorn/test
BIN=$BUILDS/build/run/bin
OUT=${OUT:-$BUILDS/results/cores-$(date +%F-%H%M)}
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
  # to DIR/hand/NAME.log, the check file DIR/hand/NAME.check; killed with its
  # seahorn after KILL_S seconds (default 300; then exit 124)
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
    OUT=$L EXTRA_OPTS="--log=bmc_core" bash "$S/run_baseline_0.2.sh" smt-bw > "$L/lit.log" 2>&1
    rerun "$L" smt-bw "--horn-bmc-check-core=$L/check/{log}"
    for suite in opsem opsem2; do
      python3 -I "$S/compare_answers.py" "$D/answers-$suite-smt-bw.txt" \
        "$L/answers-$suite-smt-bw.txt" > "$L/compare-$suite.txt" 2>&1
    done
    echo "cores lit: smt-bw done"
    L=$OUT/z3
    rm -rf "$L"; mkdir -p "$L"
    OUT=$L bash "$S/run_baseline_0.2.sh" z3direct > "$L/lit.log" 2>&1
    rerun "$L" z3direct "--log=bmc_core"
    echo "cores lit: z3direct done" ;;
  hand)
    L=$OUT/hand
    rm -rf "$L"; mkdir -p "$L"
    CORE=(--log=bmc_core)
    for s in smt-bw smt-z3 z3; do
      sea_run "cores-$s" "$M/cores.c" --horn-bmc-solver=$s "${CORE[@]}" \
        --horn-bmc-check-core="$L/cores-$s.check"
    done
    # -- no core without --log=bmc_core, and none for sat
    sea_run "cores-nolog" "$M/cores.c" --horn-bmc-solver=smt-bw \
      --horn-bmc-check-core="$L/cores-nolog.check"
    sea_run "inc-sat" "$M/inc.c" --horn-bmc-solver=smt-bw "${CORE[@]}" \
      --horn-bmc-check-core="$L/inc-sat.check"
    sea_run "inc_safe" "$M/inc_safe.c" --horn-bmc-solver=smt-bw "${CORE[@]}" \
      --horn-bmc-check-core="$L/inc_safe.check"
    # -- safe failure: local search alone proves these unsat in
    # -- preprocessing, but with cores on (other preprocessing) answers
    # -- unknown, so there is no core
    for f in cores inc_safe; do
      sea_run "$f-prop" "$M/$f.c" --horn-bmc-solver=smt-bw "${CORE[@]}" \
        --horn-bw-opt=bv-solver=prop --horn-bmc-check-core="$L/$f-prop.check"
    done
    # -- the check with cores on cannot finish: with a limit, no core and the
    # -- answer stays; with none, killed, the answer was printed first
    sea_run "cores_slow" "$M/cores_slow.c" --horn-bmc-solver=smt-bw "${CORE[@]}" \
      --horn-bmc-core-timeout=2 --horn-bmc-check-core="$L/cores_slow.check"
    KILL_S=10 sea_run "cores_slow-killed" "$M/cores_slow.c" --horn-bmc-solver=smt-bw \
      "${CORE[@]}" --horn-bmc-core-timeout=0 --horn-bmc-check-core="$L/cores_slow-killed.check"
    # -- a core constraint too large to print as a tree, in both engines;
    # -- and the direct engine's answer printed before its (slow) core
    MS=$T/opsem/memset.symbolic.unaligned.unsat.ll
    seabmc_run "memset-bw" "$MS" --horn-bmc-solver=smt-bw "${CORE[@]}" \
      --horn-bv2-allow-partial-word-memset --horn-bmc-check-core="$L/memset-bw.check"
    seabmc_run "memset-z3" "$MS" "${CORE[@]}" --horn-bv2-allow-partial-word-memset \
      --horn-bv2-lambdas
    KILL_S=60 seabmc_run "memset-z3-killed" "$MS" "${CORE[@]}" \
      --horn-bv2-allow-partial-word-memset
    # -- the smaller limit (--horn-bmc-solver-timeout) applies to the core's
    # -- check; the check file is appended to; no core after unknown
    sea_run "cores_slow-solver" "$M/cores_slow.c" --horn-bmc-solver=smt-bw "${CORE[@]}" \
      --horn-bmc-solver-timeout=2 --horn-bmc-check-core="$L/cores_slow-solver.check"
    echo "earlier line" > "$L/cores-append.check"
    sea_run "cores-append" "$M/cores.c" --horn-bmc-solver=smt-bw "${CORE[@]}" \
      --horn-bmc-check-core="$L/cores-append.check"
    seabmc_run "calloc-unknown" "$T/opsem/calloc.02.ll" --horn-bmc-solver=smt-bw \
      "${CORE[@]}" --horn-bmc-check-core="$L/calloc-unknown.check"
    echo "cores hand: done" ;;
  *) echo "ERROR: unknown part $part" >&2; exit 1 ;;
  esac
done
