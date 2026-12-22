#!/usr/bin/env bash
# Incremental BMC (plan 3.8): hand runs of sea bpf-inc on scratch/inc/*.c,
# judged by check_inc.py (the verify_all row inc, criterion I4).
#
# Usage: OUT=DIR bash scratch/run_inc.sh [BUILD]     (default BUILD: build)
# Results in DIR/hand/NAME.log (with a last line "rc N") and NAME.check (the
# --horn-bmc-inc-check file). With smt-bw and smt-z3, in both modes (push,
# the default, and assume), K = 8:
#   fail_at3.c (sat at bound 3), fail_after2.c (sat at bound 2),
#   safe_short.c (unsat for every bound), safe_forever.c (unsat within 8
#   visits), noloop_sat.c / noloop_unsat.c (one check, "no loop"), each
#   no-loop program also with sea bpf (the same answer);
# then, with each solver: twoloops.c and nested.c (refused: 2 loop heads),
# hard.c with --horn-bmc-solver-timeout=2 (unknown at bound 1), safe_short.c
# with --log=bmc_core and with --log=bmc_itp (warning, unsat), fail_at3.c
# with --log=cex --cex (sat, a harness that `sea cex` runs to the error);
# and once: the direct z3 engine, path BMC, opsem's vacuity checks (each
# refused), --horn-bw-write-cnf (warning, sat, no file), fail_after2.c
# via fe then horn (the "still has a loop" warning), legacy_mem.c
# with plain mono BMC and the legacy opsem, each solver (unsat), sea
# bnd-smt with the bound (stops before solving: warning, no answer),
# fail_at3.c with K = 2 (unsat within 2 visits), a check file that already
# has a line (appended to), and a check file that cannot be opened (an
# error, the answer still printed).
# (default DIR: $SEAHORN_BUILDS/results/inc-<date>)
# scratch/memguard.sh watches the run (DIR/memguard.log).
set -uo pipefail
URA="$(cd "$(dirname "$0")/.." && pwd)"
S=$URA/scratch
I=$S/inc
BUILDS=${SEAHORN_BUILDS:-$HOME/builds/seahorn}
BUILD=${1:-build}
BIN=$BUILDS/$BUILD/run/bin
OUT=${OUT:-$BUILDS/results/inc-$(date +%F-%H%M)}
L=$OUT/hand
K=8

killed_run() { # NAME CMD...: CMD in a fresh directory, output to
  # L/NAME.log; killed with its children after KILL_S seconds
  local name=$1
  shift
  ( cd "$(mktemp -d)" && PATH="$BIN:/opt/homebrew/opt/llvm@18/bin:$PATH" python3 -I -c '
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
inc_run() { # NAME FILE ARGS...: sea bpf-inc with the bound and a check file
  local name=$1 file=$2
  shift 2
  killed_run "$name" sea bpf-inc -m64 --bmc=opsem --horn-bmc-inc-bound=$K \
    --horn-bmc-inc-check="$L/$name.check" "$@" "$file"
}

mkdir -p "$OUT"
rm -rf "${L:?}"
mkdir -p "$L"
rm -f "$OUT/memguard.log"
# -- only this build's seahorn: another guarded run (verify_all) may be going
MEMGUARD_ONLY=${MEMGUARD_ONLY:-/$BUILD/} bash "$S/memguard.sh" "$OUT/memguard.log" &
guard=$!
trap 'kill $guard 2>/dev/null' EXIT

for s in smt-bw smt-z3; do
  for m in push assume; do
    for f in fail_at3 fail_after2 safe_short safe_forever noloop_sat noloop_unsat; do
      inc_run "$f-$s-$m" "$I/$f.c" --horn-bmc-solver=$s --horn-bmc-inc-mode=$m
    done
    for f in p2_alloca p10_alloca_loop; do
      inc_run "$f-$s-$m" "$I/$f.c" --horn-bmc-solver=$s --horn-bmc-inc-mode=$m
    done
    inc_run "tracking-$s-$m" "$I/p5_tracking.c" --horn-bmc-solver=$s \
      --horn-bmc-inc-mode=$m --horn-bv2-extra-widemem --horn-bv2-tracking-mem
    K=3
    inc_run "exact-$s-$m" "$I/p9_complete.c" --horn-bmc-solver=$s --horn-bmc-inc-mode=$m
    inc_run "rotated-$s-$m" "$I/p8_rotated.c" --horn-bmc-solver=$s --horn-bmc-inc-mode=$m
    K=8
  done
  for f in noloop_sat noloop_unsat; do
    killed_run "$f-$s-bpf" sea bpf -m64 --bmc=opsem --horn-bmc-solver=$s "$I/$f.c"
  done
  inc_run "twoloops-$s" "$I/twoloops.c" --horn-bmc-solver=$s
  inc_run "nested-$s" "$I/nested.c" --horn-bmc-solver=$s
  inc_run "hard-$s" "$I/hard.c" --horn-bmc-solver=$s --horn-bmc-solver-timeout=2
  inc_run "core-$s" "$I/safe_short.c" --horn-bmc-solver=$s --log=bmc_core \
    --horn-bmc-check-core="$L/core-$s.extra"
  inc_run "itp-$s" "$I/safe_short.c" --horn-bmc-solver=$s --log=bmc_itp \
    --horn-bmc-check-itp="$L/itp-$s.extra"
  inc_run "cex-$s" "$I/fail_at3.c" --horn-bmc-solver=$s --log=cex \
    --cex="$L/cex-$s.harness.ll"
  if [ -f "$L/cex-$s.harness.ll" ]; then
    killed_run "cex-$s-run" sea cex -m64 --run -g -o "$L/cex-$s.exe" "$I/fail_at3.c" \
      "$L/cex-$s.harness.ll"
  fi
done
inc_run z3engine "$I/fail_at3.c" --horn-bmc-solver=z3
inc_run path "$I/fail_at3.c" --horn-bmc-solver=smt-bw --bmc=path
inc_run vacuity "$I/fail_at3.c" --horn-bmc-solver=smt-bw \
  --horn-bv2-vacuity-check=antecedent
inc_run yices "$I/fail_at3.c" --horn-bmc-solver=smt-y2
K=4294967295
inc_run maxbound "$I/fail_at3.c" --horn-bmc-solver=smt-bw --horn-bw-check-bitblast="$L/maxbound.extra"
K=8
for f in calls count max vector latches branch; do
  killed_run "$f" sea horn --solve --bmc=opsem --horn-bmc-solver=smt-bw \
    --horn-bmc-inc-bound=4 --horn-bmc-inc-check="$L/$f.check" "$I/$f.ll"
done
killed_run legacy-loop sea horn --solve --bmc=mono --horn-bmc-solver=smt-bw \
  --horn-bmc-inc-bound=4 --horn-bmc-inc-check="$L/legacy-loop.check" "$I/latches.ll"
for f in horn-bmc-coi horn-vcgen-only-dataflow; do
  killed_run "$f" sea horn --solve --bmc=opsem --horn-bmc-solver=smt-bw \
    --horn-bmc-inc-bound=4 --horn-bmc-inc-check="$L/$f.check" "--$f" "$I/branch.ll"
done
killed_run mlir sea horn --solve --bmc=opsem --horn-bmc-solver=smt-bw \
  --horn-bmc-engine=sea-mlir --horn-bmc-inc-bound=4 "$I/max.ll"
killed_run no-bmc sea horn --solve --horn-bmc-inc-bound=4 "$I/max.ll"
echo keep > "$L/same.ll"
killed_run alias sea bpf-inc -m64 --horn-bmc-solver=smt-bw --horn-bmc-inc-bound=3 \
  --horn-bmc-inc-check="$L/same.ll" --cex="$L/same.ll" "$I/fail_at3.c"
killed_run standalone sea bpf-inc -m64 --horn-bmc-solver=smt-bw --horn-bmc-inc-bound=3 \
  --cex="$L/standalone.ll" "$I/fail_at3.c"
if [ -s "$L/standalone.ll" ]; then
  killed_run standalone-run sea cex -m64 --run -g -o "$L/standalone.exe" \
    "$I/fail_at3.c" "$L/standalone.ll"
fi
echo keep > "$L/ignored.smt2"
inc_run cnf "$I/fail_at3.c" --horn-bmc-solver=smt-bw --horn-bw-write-cnf="$L/cnf.cnf" \
  --horn-bw-check-bitblast="$L/cnf.extra" -o "$L/ignored.smt2"
killed_run plain-fe sea fe -m64 -o "$L/plain.bc" "$I/fail_after2.c"
killed_run plain sea horn --solve --bmc=opsem --horn-bmc-solver=smt-bw "$L/plain.bc"
for k in missing 0 -1 invalid 4294967296; do
  opt=()
  if [ "$k" != missing ]; then opt=("--horn-bmc-inc-bound=$k"); fi
  killed_run "driver-$k" sea bpf-inc -m64 --bmc=opsem --horn-bmc-solver=smt-bw \
    ${opt[@]+"${opt[@]}"} "$I/p8_rotated.c"
done
killed_run driver-cut sea bpf -m64 --bmc=opsem --horn-bmc-solver=smt-bw \
  --bound=2 --horn-bmc-inc-bound=8 "$I/p1_basic.c"
# -- plain mono BMC with the legacy opsem (no --horn-bv2) on a program whose
# -- answer depends on memory: plan 3.8 moved its set-up into mkMonoSem
for s in smt-bw smt-z3; do
  killed_run "legacy-$s" sea bpf -m64 -O0 --bmc=mono --inline --bound=8 \
    --horn-bmc-solver=$s "$I/legacy_mem.c"
done
killed_run nosolve sea bnd-smt -m64 --bmc=opsem --horn-bmc-solver=smt-bw \
  --horn-bmc-inc-bound=$K -o nosolve.smt2 "$I/fail_at3.c"
K=2
inc_run bound2 "$I/fail_at3.c" --horn-bmc-solver=smt-bw
K=8
echo "earlier line" > "$L/append.check"
inc_run append "$I/safe_short.c" --horn-bmc-solver=smt-bw
killed_run noopen sea bpf-inc -m64 --bmc=opsem --horn-bmc-solver=smt-bw \
  --horn-bmc-inc-bound=$K --horn-bmc-inc-check="$L/no/such/dir/x.check" "$I/fail_at3.c"
echo "inc hand: done"
