#!/usr/bin/env bash
# Plan 1.9 (criteria G2-G3 of the 1.9/1.10 journal): SeaHorn's mono-BMC
# suites other than opsem/opsem2 -- mcfuzz, memssa, gsa, and bmc's
# --bmc=mono lines -- with smt-z3 and smt-bw.
#
# Their RUN lines call `%sea bpf` or `%horn` directly, so lit's opsem_opts
# does not reach them. Each solver gets its own copy of the suites
# ($OUT/tests-<solver>/, next to a copy of the top lit.cfg) in which every
# mono-BMC command gets the solver option. bmc's Path BMC lines are removed
# from the copies (Path BMC with Bitwuzla is not planned, 2.4). bmc's lines
# that do not run BMC with a solver (`sea pp`, `sea pf`, `seahorn --oll`,
# the sea-mlir engine, added upstream in 2026-11) are left as they are, and
# the reruns below skip them (SOLVER_RUNS_ONLY). The SeaHorn tree is not
# modified.
#
# Then, per suite:
#   - rerun_lit_tests.py gives every RUN line's answer (lines lit skipped
#     after a failing one included) and compare_answers.py compares smt-z3
#     with smt-bw (G2);
#   - the smt-bw RUN lines are rerun with the formula check (G3), all of
#     them, into $OUT/encoding.log; their answers must equal the plain ones.
# Exits non-zero if a guard fails: the solver option missing from a BMC
# command (`sea bpf|fpf`, or seahorn with --horn-bmc, not Path BMC or the
# sea-mlir engine), a suite with no answers, or answers changed by the
# formula check. The criteria themselves are judged from the printed counts.
#
# Usage: bash scratch/run_more_suites.sh   (OUT defaults to
#   $SEAHORN_BUILDS/results/more-suites; BUILD to build)
set -euo pipefail

URA="$(cd "$(dirname "$0")/.." && pwd)"
S="$URA/scratch"
BUILD="${BUILD:-build}"
BUILDS="${SEAHORN_BUILDS:-$HOME/builds/seahorn}"
SEA_TEST="$BUILDS/$BUILD/run/share/seahorn/test"
OUT="${OUT:-$BUILDS/results/more-suites}"
LIT="${LIT:-$HOME/opt/venvs/lit/bin/lit}"
export PATH="$BUILDS/$BUILD/run/bin:/opt/homebrew/opt/llvm@18/bin:$PATH"
SUITES=(mcfuzz memssa gsa bmc)
mkdir -p "$OUT"
ENC="$OUT/encoding.log"
rm -f "$ENC"
bad=0

for cfg in smt-z3 smt-bw; do
  copy="$OUT/tests-$cfg"
  rm -rf "$copy"
  mkdir -p "$copy"
  cp "$SEA_TEST/lit.cfg" "$copy/"
  for s in "${SUITES[@]}"; do cp -R "$SEA_TEST/$s" "$copy/"; done
  # -- the solver option into every mono-BMC command; Path BMC lines out
  python3 -I - "$copy" "--horn-bmc-solver=$cfg" "${SUITES[@]}" <<'EOF'
import os, re, sys
copy, opt, suites = sys.argv[1], sys.argv[2], sys.argv[3:]
patched = removed = 0
for s in suites:
    for root, _, files in os.walk(os.path.join(copy, s)):
        for f in files:
            p = os.path.join(root, f)
            try:
                text = open(p).read()
            except UnicodeDecodeError:
                continue
            if 'RUN:' not in text:
                continue
            out, lines = [], text.split('\n')
            i = 0
            while i < len(lines):
                # -- one RUN command: a RUN line and its continuations
                if 'RUN:' not in lines[i]:
                    out.append(lines[i]); i += 1; continue
                j = i
                while lines[j].rstrip().endswith('\\') and j + 1 < len(lines):
                    j += 1
                cmd = lines[i:j + 1]
                joined = ' '.join(cmd)
                if s == 'bmc' and '--bmc=path' in joined:
                    removed += 1
                    i = j + 1  # -- Path BMC: plan 2.4
                    continue
                # -- the sea-mlir engine does not use the solver option
                if ((s != 'bmc' or '--bmc=mono' in joined)
                        and '--horn-bmc-engine=sea-mlir' not in joined):
                    k = next((n for n, l in enumerate(cmd)
                              if re.search(r'%sea (bpf|fpf)\b|%horn\b', l)), None)
                    if k is not None:
                        cmd[k] = re.sub(r'(%sea (?:bpf|fpf)\b|%horn\b)',
                                        lambda m: m.group(1) + ' ' + opt, cmd[k], count=1)
                        patched += 1
                out.extend(cmd)
                i = j + 1
            open(p, 'w').write('\n'.join(out))
print(f'{copy}: {patched} commands patched, {removed} Path BMC commands removed')
EOF
  for s in "${SUITES[@]}"; do
    work="$(mktemp -d)"
    ( cd "$work" && "$LIT" -a --time-tests "$copy/$s" ) > "$OUT/$s-$cfg.log" 2>&1 || true
    rm -rf "$work"
    # -- BMC commands: sea bpf/fpf, or seahorn with --horn-bmc; not the
    # -- sea-mlir engine (no solver option) and not Path BMC (removed)
    grep -E '^# executed command: .*/(sea (bpf|fpf) |seahorn .*--horn-bmc( |$))' "$OUT/$s-$cfg.log" \
      | grep -v -- '--horn-bmc-engine=sea-mlir' > "$OUT/$s-$cfg.bmc-commands" || true
    runs=$(wc -l < "$OUT/$s-$cfg.bmc-commands" | tr -d ' ')
    flagged=$(grep -c -- "--horn-bmc-solver=$cfg" "$OUT/$s-$cfg.bmc-commands" || true)
    summary=$( (grep -E '^ *(Passed|Failed|Unsupported|Expectedly Failed|Unresolved|Timed Out|Unexpectedly Passed) *:' \
               "$OUT/$s-$cfg.log" || echo "NO LIT SUMMARY") | tr -s ' ' | tr '\n' ';')
    echo "$s-$cfg | BMC commands: $runs, with solver flag: $flagged | $summary"
    if [ "$runs" -eq 0 ] || [ "$runs" -ne "$flagged" ]; then
      echo "GUARD FAIL $s-$cfg: $flagged of $runs commands have the solver option"; bad=1
    fi
  done
done

# -- lit names a test suite/file.c (the lit.cfg is at the copy's root), so
# -- rerun_lit_tests.py gets the copy's root as its test directory
for s in "${SUITES[@]}"; do
  for cfg in smt-z3 smt-bw; do
    SOLVER_RUNS_ONLY=1 python3 -I "$S/rerun_lit_tests.py" "$OUT/$s-$cfg.log" "$OUT/tests-$cfg" \
      'PASS|FAIL|XFAIL|XPASS' > "$OUT/answers-$s-$cfg.txt" 2>&1 || true
  done
  SOLVER_RUNS_ONLY=1 EXTRA_OPTS="--horn-bw-check-encoding=$ENC" python3 -I "$S/rerun_lit_tests.py" \
    "$OUT/$s-smt-bw.log" "$OUT/tests-smt-bw" 'PASS|FAIL|XFAIL|XPASS' \
    > "$OUT/answers-$s-smt-bw-checked.txt" 2>&1 || true
  python3 -I "$S/compare_answers.py" "$OUT/answers-$s-smt-z3.txt" \
    "$OUT/answers-$s-smt-bw.txt" > "$OUT/compare-$s.txt" 2>&1 || true
  # -- the same answers with and without the formula check
  python3 -I "$S/compare_answers.py" "$OUT/answers-$s-smt-bw.txt" \
    "$OUT/answers-$s-smt-bw-checked.txt" > "$OUT/compare-$s-checked.txt" 2>&1 || true
  lines=$(grep -cE '^\S+ +rc=' "$OUT/answers-$s-smt-bw.txt" || true)
  echo "== $s: $lines RUN lines"
  tail -2 "$OUT/compare-$s.txt"
  echo "   with the formula check: $(tail -2 "$OUT/compare-$s-checked.txt" | head -1)"
  echo "   smt-bw unknown:"
  grep -E "ans=\[[^]]*'unknown'\]" "$OUT/answers-$s-smt-bw.txt" | sed 's/^/     /' || true
  if [ "$lines" -eq 0 ]; then echo "GUARD FAIL $s: no answers"; bad=1; fi
  if grep -qE '^(DIFFERENT|BW-UNKNOWN|Z3-UNKNOWN)' "$OUT/compare-$s-checked.txt"; then
    echo "GUARD FAIL $s: the formula check changed an answer"; bad=1
  fi
done
echo "formula check: $(cut -f1 "$ENC" 2>/dev/null | sort | uniq -c | tr -s ' ' | tr '\n' ';')"
[ "$bad" -eq 0 ] && echo "MORE SUITES GUARDS OK" || { echo "MORE SUITES GUARDS FAIL"; exit 1; }
