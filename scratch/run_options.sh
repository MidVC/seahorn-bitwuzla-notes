#!/usr/bin/env bash
# Bitwuzla's engine options (--horn-bw-opt, plan 3.1): SeaHorn's own tests
# under four option configurations, hand runs that show the options reach
# Bitwuzla, and settings refused at the command line. Judged by
# check_options.py (the verify_all row options).
#
# Usage: OUT=DIR bash scratch/run_options.sh [PART ...]
#   PART (default: lit hand refuse clam), results in DIR/PART or below:
#     lit     opsem/opsem2: smt-z3 and smt-bw with no setting (DIR/default),
#             then smt-bw under each configuration (DIR/A ... DIR/D; the
#             settings are in DIR/X/options). Every RUN line is rerun for its
#             answer; opsem2's with its vacuity and assertion report lines
#     hand    scratch/vacuity/factor_assert.ll (sat, through a factoring
#             problem): mono BMC and the vacuity solver with and without
#             memory-limit=1, and --log=bw.opts; and each configuration's
#             options with --log=bw.opts (DIR/hand)
#     refuse  seahorn with each setting of scratch/options/settings.txt
#             (DIR/refuse/N.log)
#     clam    the option in build-clam, which has no Bitwuzla (DIR/clam.log)
#   (default DIR: $SEAHORN_BUILDS/results/options-<date>)
set -uo pipefail
URA="$(cd "$(dirname "$0")/.." && pwd)"
S=$URA/scratch
BUILDS=${SEAHORN_BUILDS:-$HOME/builds/seahorn}
T=$BUILDS/build/run/share/seahorn/test
BIN=$BUILDS/build/run/bin
OUT=${OUT:-$BUILDS/results/options-$(date +%F-%H%M)}
F=$S/vacuity/factor_assert.ll
parts=("$@")
[ ${#parts[@]} -eq 0 ] && parts=(lit hand refuse clam)

# -- the configurations; the unit tests' engineConfigs() has the same A to D
settings_of() {
  case $1 in
    A) echo "bv-solver=preprop" ;;
    B) echo "rewrite-level=0 preprocess=0" ;;
    C) echo "abstraction-bv-size=3 abstraction-bvadd=1 abstraction-ite=1 abstraction-eager-refine=1 abstraction-inc-bitblast=1" ;;
    D) echo "rewrite-level=1 pp-contr-ands=1 pp-elim-bvudiv=1 pp-embedded=0 pp-skeleton-preproc=0 pp-variable-subst-norm-diseq=1 pp-variable-subst-norm-bv-ineq=1 seed=7 check-model=1 check-unsat-core=1" ;;
  esac
}
opts_of() { # the seahorn options of configuration $1
  local o="" s
  for s in $(settings_of "$1"); do o="$o --horn-bw-opt=$s"; done
  # -- A also runs the vacuity checks on Bitwuzla, so they get the options
  [ "$1" = A ] && o="$o --horn-bv2-vacuity-solver=smt-bw"
  echo "${o# }"
}
rerun() { # DIR SOLVER: every RUN line of both suites, with its answer
  local L=$1 s=$2
  python3 -I "$S/rerun_lit_tests.py" "$L/opsem-$s.log" "$T/opsem" \
    'PASS|FAIL|XFAIL|XPASS' > "$L/answers-opsem-$s.txt" 2>&1
  REPORTS=1 python3 -I "$S/rerun_lit_tests.py" "$L/opsem2-$s.log" \
    "$L/opsem2-patched" 'PASS|FAIL|XFAIL|XPASS' > "$L/answers-opsem2-$s.txt" 2>&1
}
seahorn_run() { # LOG ARGS...: seahorn on factor_assert.ll, in a fresh directory
  local log=$1
  shift
  ( cd "$(mktemp -d)" && "$BIN/seahorn" "$@" "$F" ) > "$log" 2>&1
  echo "rc $?" >> "$log"
}
BMC=(--horn-solve --horn-bmc --horn-bv2 --horn-bmc-engine=mono)

mkdir -p "$OUT"
for part in "${parts[@]}"; do
  case $part in
  lit)
    L=$OUT/default
    rm -rf "$L"; mkdir -p "$L"
    OUT=$L bash "$S/run_baseline_0.2.sh" smt-z3 smt-bw > "$L/lit.log" 2>&1
    rerun "$L" smt-z3
    rerun "$L" smt-bw
    for c in A B C D; do
      L=$OUT/$c
      rm -rf "$L"; mkdir -p "$L"
      opts=$(opts_of $c)
      echo "$opts" > "$L/options"
      OUT=$L EXTRA_OPTS="$opts" bash "$S/run_baseline_0.2.sh" smt-bw > "$L/lit.log" 2>&1
      rerun "$L" smt-bw
      for suite in opsem opsem2; do
        python3 -I "$S/compare_answers.py" "$OUT/default/answers-$suite-smt-z3.txt" \
          "$L/answers-$suite-smt-bw.txt" > "$L/compare-$suite.txt" 2>&1
      done
      echo "options lit: $c done"
    done ;;
  hand)
    L=$OUT/hand
    rm -rf "$L"; mkdir -p "$L"
    seahorn_run "$L/bmc-bw.log" "${BMC[@]}" --horn-bmc-solver=smt-bw
    seahorn_run "$L/bmc-bw-mem1.log" "${BMC[@]}" --horn-bmc-solver=smt-bw \
      --horn-bw-opt=memory-limit=1
    seahorn_run "$L/bmc-z3-mem1.log" "${BMC[@]}" --horn-bmc-solver=smt-z3 \
      --horn-bw-opt=memory-limit=1
    VAC=(--horn-bmc-solver=smt-z3 --horn-bv2-vacuity-check=all
         --horn-bv2-vacuity-solver=smt-bw)
    seahorn_run "$L/vac-bw.log" "${BMC[@]}" "${VAC[@]}"
    seahorn_run "$L/vac-bw-mem1.log" "${BMC[@]}" "${VAC[@]}" \
      --horn-bw-opt=memory-limit=1
    seahorn_run "$L/log-none.log" "${BMC[@]}" --horn-bmc-solver=smt-bw --log=bw.opts
    # -- seed twice: the later setting counts; preprocess=1 is the default,
    # -- but is logged (Bitwuzla treats a setting as set)
    seahorn_run "$L/log-set.log" "${BMC[@]}" --horn-bmc-solver=smt-bw --log=bw.opts \
      --horn-bw-opt=bv-solver=preprop --horn-bw-opt=seed=7 \
      --horn-bw-opt=rewrite-level=1 --horn-bw-opt=seed=8 --horn-bw-opt=preprocess=1
    # -- two Bitwuzla solvers in one run (BMC and vacuity): a line each
    seahorn_run "$L/log-two.log" "${BMC[@]}" --horn-bmc-solver=smt-bw \
      --horn-bv2-vacuity-check=all --horn-bv2-vacuity-solver=smt-bw \
      --log=bw.opts --horn-bw-opt=abstraction=0
    # -- each configuration's options, as the lit runs give them, reach
    # -- Bitwuzla: the options logged by each Bitwuzla solver (A's vacuity
    # -- solver is one), and the answers (word splitting of opts_of intended)
    for c in A B C D; do
      settings_of $c > "$L/config-$c.settings"
      seahorn_run "$L/config-$c.log" "${BMC[@]}" --horn-bmc-solver=smt-bw \
        --horn-bv2-vacuity-check=all --log=bw.opts $(opts_of $c)
    done
    echo "options hand: done" ;;
  refuse)
    L=$OUT/refuse
    rm -rf "$L"; mkdir -p "$L"
    k=0
    while IFS='|' read -r kind setting; do
      case $kind in bad|refused|good) ;; *) continue ;; esac
      k=$((k + 1))
      { echo "# kind: $kind"; echo "# setting: $setting"; } > "$L/$k.log"
      seahorn_run "$L/$k.tmp" "${BMC[@]}" --horn-bmc-solver=smt-bw \
        "--horn-bw-opt=$setting"
      cat "$L/$k.tmp" >> "$L/$k.log"
      rm -f "$L/$k.tmp"
    done < "$S/options/settings.txt"
    echo "options refuse: $k settings" ;;
  clam)
    CB=$BUILDS/build-clam/run/bin/seahorn
    { echo "# build-clam: $("$CB" --version 2>&1 | grep -m1 -i 'seahorn version')"
      ( cd "$(mktemp -d)" && "$CB" "${BMC[@]}" --horn-bmc-solver=smt-z3 \
          --horn-bw-opt=seed=1 "$F" ); echo "rc $?"; } > "$OUT/clam.log" 2>&1
    echo "options clam: done" ;;
  *) echo "ERROR: unknown part $part" >&2; exit 1 ;;
  esac
done
