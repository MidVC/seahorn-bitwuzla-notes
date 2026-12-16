#!/usr/bin/env bash
# Sets up the benchmark folder that run_bench.sh reads:
#   BENCH/sv-benchmarks/          SV-COMP's benchmarks at tag svcomp26, only
#                                 the folders the set uses (about 110 MB)
#   BENCH/random/p0046.c          the random program (a copy of ./p0046.c)
#   BENCH/manifest-svcomp26.tsv   the fixed set, a copy of the published one
#
# Usage: bash setup.sh [BENCH]   (default $SEAHORN_BUILDS/bench, with
#                                 SEAHORN_BUILDS default ~/builds/seahorn)
#
# Each run checks every task file and input against the manifest's SHA-256,
# so a wrong checkout stops the run instead of changing the set. SV-COMP's
# files are only read, hashed and compiled here, never run.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
BENCH=${1:-${SEAHORN_BUILDS:-$HOME/builds/seahorn}/bench}
TAG=svcomp26
COMMIT=7efe28dd29576b46927b7a34e8f742bd90966a75
URL=https://gitlab.com/sosy-lab/benchmarking/sv-benchmarks.git
MANIFEST=$HERE/../results/bench-2026-12-02-95567415/manifest-svcomp26.tsv
MANIFEST_SHA=b298bf838ee97a4b905c7fbcf451a5186c2f80565241ea8dbd431c6fb327a87e
DIRS=(bitvector bitvector-regression bitvector-loops array-examples
      array-industry-pattern reducercommutativity array-tiling array-programs
      array-crafted array-multidimensional array-patterns array-cav19
      array-lopstr16 array-fpi array-memsafety array-memsafety-realloc
      aws-c-common)

sha() { shasum -a 256 "$1" | cut -d' ' -f1; }

mkdir -p "$BENCH/random"
SV=$BENCH/sv-benchmarks
if [ ! -d "$SV/.git" ]; then
  git init -q "$SV"
  git -C "$SV" remote add origin "$URL"
  git -C "$SV" config core.sparseCheckout true
  {
    echo '/c/*.set'
    echo '/c/*.prp'
    echo '/c/properties/'
    for d in "${DIRS[@]}"; do echo "/c/$d/"; done
  } > "$SV/.git/info/sparse-checkout"
  git -C "$SV" fetch -q --depth 1 --filter=blob:none origin "refs/tags/$TAG:refs/tags/$TAG"
  git -C "$SV" checkout -q "$TAG"
fi
head=$(git -C "$SV" rev-parse HEAD)
[ "$head" = "$COMMIT" ] || { echo "ERROR: $SV is at $head, not $TAG ($COMMIT)" >&2; exit 1; }

cp "$HERE/p0046.c" "$BENCH/random/p0046.c"
if [ -e "$BENCH/manifest-svcomp26.tsv" ]; then
  [ "$(sha "$BENCH/manifest-svcomp26.tsv")" = "$MANIFEST_SHA" ] ||
    { echo "ERROR: $BENCH/manifest-svcomp26.tsv differs from the published one" >&2; exit 1; }
else
  cp "$MANIFEST" "$BENCH/manifest-svcomp26.tsv"
  chmod a-w "$BENCH/manifest-svcomp26.tsv"
fi
[ "$(sha "$BENCH/manifest-svcomp26.tsv")" = "$MANIFEST_SHA" ] ||
  { echo "ERROR: the published manifest's SHA-256 is not $MANIFEST_SHA" >&2; exit 1; }
echo "SETUP $BENCH: sv-benchmarks at $TAG ($COMMIT), p0046.c, manifest $MANIFEST_SHA"
