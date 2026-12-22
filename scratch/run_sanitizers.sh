#!/usr/bin/env bash
# Plan 1.10, criterion S1: sanitizers on the Bitwuzla backend.
#
# UndefinedBehaviorSanitizer (build-ubsan, scratch/build_seahorn_ubsan.sh):
#   - units_bitwuzla, default fuzz size;
#   - opsem/opsem2 with smt-bw (lit, through run_baseline_0.2.sh);
#   - RANDOM_N random programs (scratch/random_programs.py) with both
#     solvers, so arrays and lambdas run under UBSan too (the harnesses
#     are built by the main build, CEX_BUILD=build).
#   UBSan prints "runtime error:" with the file and line on stderr, which the
#   lit -a log and the run logs keep. Reports are counted per source file;
#   those in the Bitwuzla files (*Bitwuzla*, EncodingCheck.cc) fail S1.
# Guard Malloc (heap overruns, use after free; AddressSanitizer hangs at
#   start-up with Homebrew LLVM 18 on this macOS, 2026-11-08 journal):
#   units_bitwuzla of the main build, with the default 300 formulas.
#
# Usage: bash scratch/run_sanitizers.sh OUTDIR
set -uo pipefail

URA="$(cd "$(dirname "$0")/.." && pwd)"
S="$URA/scratch"
BUILDS="${SEAHORN_BUILDS:-$HOME/builds/seahorn}"
OUT="${1:?usage: run_sanitizers.sh OUTDIR}"
RANDOM_N="${RANDOM_N:-200}"
mkdir -p "$OUT"

bash "$S/build_seahorn_ubsan.sh" > "$OUT/build-ubsan.log" 2>&1 \
  || { echo "SANITIZERS FAIL: build-ubsan did not build"; exit 1; }

"$BUILDS/build-ubsan/units/units_bitwuzla" --no-breaks > "$OUT/ubsan-units.log" 2>&1
urc=$?
BUILD=build-ubsan OUT="$OUT/lit" bash "$S/run_baseline_0.2.sh" smt-bw > "$OUT/ubsan-lit.log" 2>&1
# -- harnesses are linked by the main build's sea cex: build-ubsan's
# -- libsea-rt is instrumented, and sea cex does not link UBSan's runtime
BUILD=build-ubsan CEX_BUILD=build JOBS=8 python3 -I "$S/random_programs.py" "$RANDOM_N" ubsan "$OUT/random" \
  > "$OUT/ubsan-random.log" 2>&1
rrc=$?

# -- every UBSan report, by source file and line
grep -rhoE '[^ :]+\.(cc|cpp|hh|h|c):[0-9]+:[0-9]+: runtime error: .*' \
  "$OUT/ubsan-units.log" "$OUT/lit" "$OUT/random/runs" 2>/dev/null \
  | sed -E 's/:[0-9]+: runtime error:/: runtime error:/' | sort | uniq -c | sort -rn \
  > "$OUT/ubsan-reports.txt"
# -- control: a report from deliberate undefined behaviour, built with the
# -- same flags, must come through the same grep (or the count proves nothing)
printf 'int main(int c, char **v) { int x = 2147483647; return (x + c) > 0; }\n' > "$OUT/ub-control.c"
/opt/homebrew/opt/llvm@18/bin/clang -fsanitize=undefined -fno-omit-frame-pointer \
  "$OUT/ub-control.c" -o "$OUT/ub-control" 2>/dev/null
"$OUT/ub-control" > "$OUT/ub-control.log" 2>&1
control=$(grep -hoE '[^ :]+\.(cc|cpp|hh|h|c):[0-9]+:[0-9]+: runtime error: .*' "$OUT/ub-control.log" | wc -l | tr -d ' ')
echo "SANITIZERS control (signed overflow): $control report(s)"
total=$(awk '{s += $1} END {print s + 0}' "$OUT/ubsan-reports.txt")
ours=$(grep -E 'Bitwuzla|EncodingCheck' "$OUT/ubsan-reports.txt" | awk '{s += $1} END {print s + 0}')
lit=$(grep -h 'smt-bw |' "$OUT/ubsan-lit.log" | sed -E 's/.*\| //' | paste -sd ' ' -)
echo "SANITIZERS ubsan units: rc $urc, $(grep -m1 'test cases:' "$OUT/ubsan-units.log" | tr -s ' ')"
echo "SANITIZERS ubsan lit smt-bw: $lit"
echo "SANITIZERS ubsan random: rc $rrc, $(grep -m1 '^RANDOM PROGRAMS' "$OUT/ubsan-random.log")"
echo "SANITIZERS ubsan reports: $total in all, $ours in the Bitwuzla files (list: ubsan-reports.txt)"

# -- Guard Malloc on the main build's unit tests
# Use the unit binary's own default sizes even if the build used a larger
# option sweep. At 100 formulas the incremental fuzzer misses its UNSAT floor.
DYLD_INSERT_LIBRARIES=/usr/lib/libgmalloc.dylib BITWUZLA_FUZZ_N=300 BITWUZLA_FUZZ_OPT_N=50 \
  "$BUILDS/build/units/units_bitwuzla" --no-breaks > "$OUT/gmalloc-units.log" 2>&1
grc=$?
echo "SANITIZERS gmalloc units: rc $grc, $(grep -m1 'test cases:' "$OUT/gmalloc-units.log" | tr -s ' ')"

[ $urc -eq 0 ] && [ $grc -eq 0 ] && [ $rrc -eq 0 ] && [ "$ours" -eq 0 ] && [ "$control" -ge 1 ] \
  && echo "SANITIZERS PASS" || { echo "SANITIZERS FAIL"; exit 1; }
