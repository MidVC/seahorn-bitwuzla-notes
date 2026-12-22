#!/usr/bin/env bash
# Plan 1.10 (sanitizers): the main build, with UndefinedBehaviorSanitizer on
# SeaHorn's own code (sea-dsa and the Bitwuzla adapter included). LLVM, Z3 and
# Bitwuzla are prebuilt libraries and stay uninstrumented.
#
# AddressSanitizer from Homebrew LLVM 18 hangs at start-up on this macOS
# (2026-11-08 journal), so heap errors are checked with Guard Malloc instead.
#
# Reports are printed and the run goes on (recover mode); run with
#   UBSAN_OPTIONS=print_stacktrace=1:log_path=DIR/ubsan
# to collect them, one file per process.
#
# Usage: bash scratch/build_seahorn_ubsan.sh   # tree: $SEAHORN_BUILDS/build-ubsan
set -euo pipefail

URA=$(cd "$(dirname "$0")/.." && pwd)
SRC=$URA/seahorn
BLD=${BLD:-${SEAHORN_BUILDS:-$HOME/builds/seahorn}/build-ubsan}
LLVM=/opt/homebrew/opt/llvm@18
BW=${BITWUZLA_HOME:-$HOME/opt/bitwuzla-0.9.1}
SAN="-fsanitize=undefined -fno-omit-frame-pointer"

# -- the same configuration as build_seahorn.sh, plus $SAN
cmake -S "$SRC" -B "$BLD" -GNinja \
  -DCMAKE_BUILD_TYPE=RelWithDebInfo \
  -DCMAKE_C_COMPILER=$LLVM/bin/clang \
  -DCMAKE_CXX_COMPILER=$LLVM/bin/clang++ \
  -DCMAKE_C_FLAGS="$SAN" \
  -DCMAKE_CXX_FLAGS="-nostdinc++ -I$LLVM/include/c++/v1 -D_LIBCPP_ENABLE_CXX17_REMOVED_UNARY_BINARY_FUNCTION $SAN" \
  -DCMAKE_EXE_LINKER_FLAGS="$SAN" \
  -DCMAKE_SHARED_LINKER_FLAGS="$SAN" \
  -DCMAKE_MODULE_LINKER_FLAGS="$SAN" \
  -DBOOST_ROOT=/opt/homebrew/opt/boost \
  -DLLVM_DIR=$LLVM/lib/cmake/llvm \
  -DZ3_ROOT=/opt/homebrew/opt/z3 \
  -DCMAKE_INSTALL_PREFIX="$BLD/run" \
  -DBITWUZLA_HOME="$BW" \
  -DWITH_CLAM=OFF

# -- OneDrive is not involved here, but a ninja hiccup is retried once
cmake --build "$BLD" --target install || cmake --build "$BLD" --target install
cmake --build "$BLD" --target units_bitwuzla
"$BLD/run/bin/seahorn" --version
echo "BUILD OK"
