#!/usr/bin/env bash
# CNF and AIGER export (plan 3.5): SeaHorn's own tests with smt-bw and
# --horn-bw-check-bitblast, with a Bitwuzla built with AIGER (each RUN line's
# CNF and AIGER file checked by Z3); and hand runs. Judged by check_cnf.py
# (the verify_all row cnf).
#
# Usage: OUT=DIR bash scratch/run_cnf.sh [PART ...]
#   PART (default: lit hand), results in DIR/PART or below:
#     lit   opsem/opsem2 with smt-bw and --horn-bw-check-bitblast, run from
#           BUILD/run-aiger/bin (scratch/aiger_run.sh) (DIR/bw); every RUN
#           line rerun with --horn-bw-check-bitblast=DIR/bw/check/TEST#k and
#           its output kept (DIR/bw/out/SUITE); its answers compared with the
#           default smt-bw run's. The default answers come from DEFAULT=DIR2
#           if it has them (verify_all passes the options row's), else they
#           are made in DIR/default
#     hand  scratch/mwe/cnf.c (unsat) and scratch/cnf/cnf_sat.c (sat): the
#           CNF written and checked, z3 -dimacs on it; with the installed
#           Bitwuzla, the AIGER file refused; .aag and .aig from run-aiger,
#           read back here by check_cnf.py --aiger (its own reader) and given
#           to z3 -dimacs; smt-z3 and the direct z3 engine (refused); local
#           search alone, unknown and sat (no file); scratch/cnf/cnf_hard.c
#           under a 2 s limit (unknown, the CNF of the whole formula kept)
#           and cnf_hard_mem.c (an array: refused); an unwritable path (an
#           error); a .gz name (refused); a check file that already has a
#           line (appended to); no new option (nothing written); a TMPDIR
#           that does not exist (refused); the AIGER file named like the
#           CNF (no AIGER file), a check file naming the CNF (an error, no
#           file), a .gz CNF name (refused), and seahorn killed while it
#           writes the CNF (no temporary file left) (DIR/hand)
#   (default DIR: $SEAHORN_BUILDS/results/cnf-<date>)
# Each hand run has its own TMPDIR (DIR/hand/NAME.tmp), so the checker can
# see that no temporary bit-blast directory is left. The lit runs use 4
# workers (LIT_JOBS), and scratch/memguard.sh watches the whole run
# (DIR/memguard.log; check_cnf.py fails on any kill).
set -uo pipefail
URA="$(cd "$(dirname "$0")/.." && pwd)"
S=$URA/scratch
BUILDS=${SEAHORN_BUILDS:-$HOME/builds/seahorn}
BUILD=${BUILD:-build}  # the build tree under $BUILDS
T=$BUILDS/$BUILD/run/share/seahorn/test
BIN=$BUILDS/$BUILD/run/bin
AIG_BIN=$BUILDS/$BUILD/run-aiger/bin
OUT=${OUT:-$BUILDS/results/cnf-$(date +%F-%H%M)}
M=$S/mwe
C=$S/cnf
parts=("$@")
[ ${#parts[@]} -eq 0 ] && parts=(lit hand)

rerun() { # DIR SOLVER EXTRA: every RUN line of both suites, with its answer
  # and its output, from run-aiger
  local L=$1 s=$2 extra=$3
  BIN_DIR="$AIG_BIN" EXTRA_OPTS="$extra" SAVE_OUTPUT="$L/out/opsem" \
    python3 -I "$S/rerun_lit_tests.py" \
    "$L/opsem-$s.log" "$T/opsem" 'PASS|FAIL|XFAIL|XPASS' > "$L/answers-opsem-$s.txt" 2>&1
  BIN_DIR="$AIG_BIN" EXTRA_OPTS="$extra" SAVE_OUTPUT="$L/out/opsem2" \
    python3 -I "$S/rerun_lit_tests.py" \
    "$L/opsem2-$s.log" "$L/opsem2-patched" 'PASS|FAIL|XFAIL|XPASS' \
    > "$L/answers-opsem2-$s.txt" 2>&1
}
sea_run() { # NAME FILE ARGS...: sea bpf on FILE (from $RUN_BIN, default the
  # installed tree) in a fresh directory, output to DIR/hand/NAME.log
  local name=$1 file=$2
  shift 2
  killed_run "$name" sea bpf -m64 --bmc=opsem "$@" "$file"
}
killed_run() { # NAME CMD...: CMD in a fresh directory with TMPDIR
  # DIR/hand/NAME.tmp, output to DIR/hand/NAME.log; killed with its children
  # after KILL_S seconds
  local name=$1
  shift
  mkdir -p "$L/$name.tmp"
  ( cd "$(mktemp -d)" && TMPDIR="${RUN_TMPDIR:-$L/$name.tmp/}" PATH="${RUN_BIN:-$BIN}:$PATH" \
    python3 -I -c '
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
z3_on() { # FILE NAME: z3 -dimacs on FILE (none: "no file"), to DIR/hand/NAME
  if [ -f "$1" ]; then z3 -T:60 -dimacs "$1" > "$L/$2" 2>&1; else echo "no file" > "$L/$2"; fi
}

mkdir -p "$OUT"
export LIT_JOBS=${LIT_JOBS:-4}
rm -f "$OUT/memguard.log"
bash "$S/memguard.sh" "$OUT/memguard.log" &
guard=$!
trap 'kill $guard 2>/dev/null' EXIT
# -- the AIGER copies of this build's seahorn (and units_bitwuzla)
bash "$S/aiger_run.sh" "$BUILD" > "$OUT/aiger_run.log" 2>&1 ||
  { cat "$OUT/aiger_run.log" >&2; exit 1; }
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
    BIN_DIR="$AIG_BIN" OUT=$L EXTRA_OPTS="--horn-bw-check-bitblast=$L/lit-check.log" \
      bash "$S/run_baseline_0.2.sh" smt-bw > "$L/lit.log" 2>&1
    rerun "$L" smt-bw "--horn-bw-check-bitblast=$L/check/{log}"
    for suite in opsem opsem2; do
      python3 -I "$S/compare_answers.py" "$D/answers-$suite-smt-bw.txt" \
        "$L/answers-$suite-smt-bw.txt" > "$L/compare-$suite.txt" 2>&1
    done
    echo "cnf lit: smt-bw done" ;;
  hand)
    L=$OUT/hand
    rm -rf "$L"; mkdir -p "$L"
    BW=(--horn-bmc-solver=smt-bw)
    # -- the CNF, written and checked; the AIGER file refused by the
    # -- installed Bitwuzla (no AIGER), the CNF still written
    sea_run "cnf-bw" "$M/cnf.c" "${BW[@]}" --horn-bw-write-cnf="$L/cnf-bw.cnf" \
      --horn-bw-write-aiger="$L/cnf-bw.aag" --horn-bw-check-bitblast="$L/cnf-bw.check"
    z3_on "$L/cnf-bw.cnf" cnf-bw.z3
    sea_run "sat-bw" "$C/cnf_sat.c" "${BW[@]}" --horn-bw-write-cnf="$L/sat-bw.cnf" \
      --horn-bw-check-bitblast="$L/sat-bw.check"
    z3_on "$L/sat-bw.cnf" sat-bw.z3
    # -- AIGER, ASCII and binary, from the Bitwuzla built with it; read back
    # -- by the checker's own reader and given to z3
    RUN_BIN=$AIG_BIN sea_run "aag" "$M/cnf.c" "${BW[@]}" --horn-bw-write-cnf="$L/aag.cnf" \
      --horn-bw-write-aiger="$L/aag.aag" --horn-bw-check-bitblast="$L/aag.check"
    RUN_BIN=$AIG_BIN sea_run "aig" "$M/cnf.c" "${BW[@]}" \
      --horn-bw-write-aiger="$L/aig.aig" --horn-bw-check-bitblast="$L/aig.check"
    RUN_BIN=$AIG_BIN sea_run "aig-sat" "$C/cnf_sat.c" "${BW[@]}" \
      --horn-bw-write-aiger="$L/aig-sat.aig" --horn-bw-check-bitblast="$L/aig-sat.check"
    for n in aag.aag aig.aig aig-sat.aig; do
      if [ -f "$L/$n" ]; then
        python3 -I "$S/check_cnf.py" --aiger "$L/$n" "$L/$n.cnf" > "$L/$n.read" 2>&1 &&
          z3_on "$L/$n.cnf" "$n.z3"
      else
        echo "no file" > "$L/$n.read"
      fi
    done
    # -- refused: another solver, the direct z3 engine, local search alone
    sea_run "smt-z3" "$M/cnf.c" --horn-bmc-solver=smt-z3 \
      --horn-bw-write-cnf="$L/smt-z3.cnf" --horn-bw-check-bitblast="$L/smt-z3.check"
    sea_run "z3" "$M/cnf.c" --horn-bw-write-cnf="$L/z3.cnf" \
      --horn-bw-check-bitblast="$L/z3.check"
    sea_run "prop" "$M/cnf.c" "${BW[@]}" --horn-bw-opt=bv-solver=prop \
      --horn-bw-write-cnf="$L/prop.cnf" --horn-bw-check-bitblast="$L/prop.check"
    sea_run "prop-sat" "$M/localsearch.c" "${BW[@]}" --horn-bw-opt=bv-solver=prop \
      --horn-bw-write-cnf="$L/prop-sat.cnf" --horn-bw-check-bitblast="$L/prop-sat.check"
    # -- a time limit: the whole formula kept (no check: Z3 cannot decide
    # -- it either); with an array, refused
    sea_run "hard" "$C/cnf_hard.c" "${BW[@]}" --horn-bmc-solver-timeout=2 \
      --horn-bw-write-cnf="$L/hard.cnf"
    sea_run "hard-mem" "$C/cnf_hard_mem.c" "${BW[@]}" --horn-bmc-solver-timeout=2 \
      --horn-bw-write-cnf="$L/hard-mem.cnf"
    # -- an unwritable path, a compressed AIGER name (from run-aiger, so the
    # -- name is the reason), a check file that already has a line, and no
    # -- new option
    sea_run "unwritable" "$M/cnf.c" "${BW[@]}" \
      --horn-bw-write-cnf=/nonexistent-sea-dir/x.cnf
    RUN_BIN=$AIG_BIN sea_run "gz" "$M/cnf.c" "${BW[@]}" \
      --horn-bw-write-aiger="$L/gz.aag.gz"
    echo "earlier line" > "$L/append.check"
    sea_run "append" "$M/cnf.c" "${BW[@]}" --horn-bw-check-bitblast="$L/append.check"
    sea_run "none" "$M/cnf.c" "${BW[@]}"
    # -- no temporary directory can be made (TMPDIR names none): refused
    RUN_TMPDIR=/nonexistent-sea-tmp/ sea_run "notmp" "$M/cnf.c" "${BW[@]}" \
      --horn-bw-write-cnf="$L/notmp.cnf"
    # -- (after the review) the AIGER file named like the CNF (from
    # -- run-aiger, so the name is the reason); a check file naming the CNF;
    # -- a compressed CNF name
    RUN_BIN=$AIG_BIN sea_run "same" "$M/cnf.c" "${BW[@]}" --horn-bw-write-cnf="$L/same.cnf" \
      --horn-bw-write-aiger="$L/same.cnf" --horn-bw-check-bitblast="$L/same.check"
    sea_run "samelog" "$M/cnf.c" "${BW[@]}" --horn-bw-write-cnf="$L/samelog.cnf" \
      --horn-bw-check-bitblast="$L/samelog.cnf"
    sea_run "gzcnf" "$M/cnf.c" "${BW[@]}" --horn-bw-write-cnf="$L/gzcnf.cnf.gz" \
      --horn-bw-check-bitblast="$L/gzcnf.check"
    # -- (survivors of the 3.5 bug run) the z3 engine with only an AIGER
    # -- name; a .xz AIGER name; a CNF and a check file that exist already
    # -- (rewritten, appended to); a check file naming the AIGER file; SeaHorn
    # -- not solving (sea bnd-smt), with each engine; a sat run with its
    # -- counterexample, which comes before the second check
    sea_run "z3-aig" "$M/cnf.c" --horn-bw-write-aiger="$L/z3-aig.aag"
    RUN_BIN=$AIG_BIN sea_run "xz" "$M/cnf.c" "${BW[@]}" \
      --horn-bw-write-aiger="$L/xz.aig.xz"
    echo "old" > "$L/rewrite.cnf"
    echo "earlier line" > "$L/rewrite.check"
    sea_run "rewrite" "$M/cnf.c" "${BW[@]}" --horn-bw-write-cnf="$L/rewrite.cnf" \
      --horn-bw-check-bitblast="$L/rewrite.check"
    RUN_BIN=$AIG_BIN sea_run "samelogaig" "$M/cnf.c" "${BW[@]}" \
      --horn-bw-write-aiger="$L/samelogaig.aag" \
      --horn-bw-check-bitblast="$L/samelogaig.aag"
    killed_run "nosolve" sea bnd-smt -m64 --bmc=opsem "${BW[@]}" \
      --horn-bw-write-cnf="$L/nosolve.cnf" -o "$L/nosolve.smt2" "$M/cnf.c"
    killed_run "nosolve-z3" sea bnd-smt -m64 --bmc=opsem \
      --horn-bw-write-cnf="$L/nosolve-z3.cnf" -o "$L/nosolve-z3.smt2" "$M/cnf.c"
    sea_run "sat-cex" "$C/cnf_sat.c" "${BW[@]}" --horn-bw-write-cnf="$L/sat-cex.cnf" \
      --log=cex --cex="$L/sat-cex.ll"
    # -- killed (SIGTERM) while the second check writes the CNF (2 s limit,
    # -- so the temporary file stays about 2 s): no temporary file left
    ( sea_run "killed" "$C/cnf_hard.c" "${BW[@]}" --horn-bmc-solver-timeout=2 \
      --horn-bw-write-cnf="$L/killed.cnf" ) &
    kp=$!
    seen=no
    for _ in $(seq 1 600); do
      if compgen -G "$L/killed.tmp/sea-bitblast-*/bitblast.cnf" > /dev/null; then
        seen=yes
        pkill -TERM -f "bin/seahorn .*$L/killed\.cnf"
        break
      fi
      sleep 0.05
    done
    wait $kp
    echo "temporary CNF seen and seahorn sent SIGTERM: $seen" >> "$L/killed.log"
    echo "cnf hand: done" ;;
  *) echo "ERROR: unknown part $part" >&2; exit 1 ;;
  esac
done
