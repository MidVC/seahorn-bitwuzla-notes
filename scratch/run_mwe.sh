#!/usr/bin/env bash
# Run every example in scratch/mwe/ with smt-z3 and smt-bw, and compare each
# answer with the file's "Expected:" line.
# - Extra sea flags come from a "// Flags:" line.
# - A "// Command:" line replaces `bpf` with its words (plan 3.8: bpf-inc
#   and its bound).
# - A file with a "// Pending:" line may answer unknown with smt-bw; the line
#   names the plan step that will make it work.
# Usage: bash scratch/run_mwe.sh [BUILD]     (default: build)
# Exits non-zero on a wrong or missing answer, a file without an "Expected:"
# line, a sea run that exits non-zero, or no examples at all.
set -uo pipefail

URA="$(cd "$(dirname "$0")/.." && pwd)"
BUILD="${1:-build}"
BUILDS="${SEAHORN_BUILDS:-$HOME/builds/seahorn}"   # build trees, outside OneDrive
export PATH="$BUILDS/$BUILD/run/bin:/opt/homebrew/opt/llvm@18/bin:$PATH"

answer() { # solver file flags...; the answer, or rc=N if sea failed
  local solver=$1 file=$2 out rc
  shift 2
  out=$(sea "${command[@]}" -m64 --bmc=opsem "$@" --horn-bmc-solver="$solver" "$file" 2>&1)
  rc=$?
  if [ $rc -ne 0 ]; then
    echo "rc=$rc"
  else
    printf '%s\n' "$out" | grep -E '^(sat|unsat|unknown)$' | tail -1
  fi
}

status=0
shopt -s nullglob
files=("$URA"/scratch/mwe/*.c)
if [ ${#files[@]} -eq 0 ]; then
  echo "no examples in $URA/scratch/mwe"
  exit 1
fi
for f in "${files[@]}"; do
  expected=$(grep -m1 -oE 'Expected: (sat|unsat)' "$f" | awk '{print $2}')
  read -r -a flags <<<"$(grep -m1 '^// Flags:' "$f" | sed 's#^// Flags:##')"
  read -r -a command <<<"$(grep -m1 '^// Command:' "$f" | sed 's#^// Command:##')"
  [ ${#command[@]} -eq 0 ] && command=(bpf)
  pending=$(grep -c '^// Pending:' "$f")
  z=$(answer smt-z3 "$f" ${flags[@]+"${flags[@]}"})
  b=$(answer smt-bw "$f" ${flags[@]+"${flags[@]}"})
  if [ -z "$expected" ]; then
    verdict="NO-EXPECTED"; status=1
  elif [ "$z" != "$expected" ]; then
    verdict="Z3-DIFFERS"; status=1
  elif [ "$b" = "$expected" ]; then
    verdict=OK
  elif [ "$b" = unknown ] && [ "$pending" -gt 0 ]; then
    verdict=PENDING
  else
    verdict=FAIL; status=1
  fi
  printf '%-18s expected %-6s smt-z3 %-8s smt-bw %-8s %s\n' "$(basename "$f")" \
    "$expected" "${z:-none}" "${b:-none}" "$verdict"
done
echo "EXAMPLES: ${#files[@]} files"
exit $status
