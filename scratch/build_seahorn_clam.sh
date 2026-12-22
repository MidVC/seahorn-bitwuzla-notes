#!/usr/bin/env bash
# Plan step 0.3: a second SeaHorn build with Clam/Crab.
#
# The main build (scratch/build_seahorn.sh) keeps WITH_CLAM=OFF, as upstream
# CI does. Both trees live in $SEAHORN_BUILDS (default ~/builds/seahorn),
# outside OneDrive, since 2026-11-08.
# PathBmc is a stub without HAVE_CLAM (lib/seahorn/PathBmc.cc:3), so Phase 2.4
# and test/bmc need this separate tree. Same compiler, flags, LLVM, Z3 and
# build type as the main build. It differs in WITH_CLAM, and it has no
# Bitwuzla (no BITWUZLA_HOME, and AUTO finds none) until plan 2.4, so no tree
# builds Clam and Bitwuzla together yet.
#
# No Yices: SeaHorn's Yices2SolverImpl.cc uses STATUS_* names that Yices 2.7.0
# (the only Homebrew version) renamed to YICES_STATUS_*. To add Yices later,
# point YICES2=... at a 2.6.x install (upstream CI pins 2.6.1).
#
# Prerequisite (done once): crab cloned at seahorn/clam/crab
#   git clone -b dev https://github.com/seahorn/crab.git seahorn/clam/crab
#
# Usage: bash scratch/build_seahorn_clam.sh        # configure + build + units
set -euo pipefail

URA=$(cd "$(dirname "$0")/.." && pwd)
SRC=$URA/seahorn
BLD=${BLD:-${SEAHORN_BUILDS:-$HOME/builds/seahorn}/build-clam}
LLVM=/opt/homebrew/opt/llvm@18

[ -f "$SRC/clam/crab/CMakeLists.txt" ] || {
  echo "missing $SRC/clam/crab (see header)" >&2; exit 1; }

# CMAKE_CXX_FLAGS and BOOST_ROOT are those of the main build.
# Without the libc++ flags, sea-dsa's Info.hh:90 fails: std::unary_function
# is removed in C++17 mode of LLVM 18's libc++.
cmake -S "$SRC" -B "$BLD" -GNinja \
  -DCMAKE_BUILD_TYPE=RelWithDebInfo \
  -DCMAKE_C_COMPILER=$LLVM/bin/clang \
  -DCMAKE_CXX_COMPILER=$LLVM/bin/clang++ \
  -DCMAKE_CXX_FLAGS="-nostdinc++ -I$LLVM/include/c++/v1 -D_LIBCPP_ENABLE_CXX17_REMOVED_UNARY_BINARY_FUNCTION" \
  -DBOOST_ROOT=/opt/homebrew/opt/boost \
  -DLLVM_DIR=$LLVM/lib/cmake/llvm \
  -DZ3_ROOT=/opt/homebrew/opt/z3 \
  -DYICES2_HOME="${YICES2:-}" \
  -DCMAKE_INSTALL_PREFIX="$BLD/run" \
  -DWITH_CLAM=ON

grep -E '^(WITH_CLAM|YICES2_LIBRARY|Z3_LIBRARY|CMAKE_BUILD_TYPE|CMAKE_CXX_FLAGS):' \
  "$BLD/CMakeCache.txt"
grep -q '^#define HAVE_CLAM' "$BLD/include/seahorn/config.h" || {
  echo "HAVE_CLAM not defined after configure" >&2; exit 1; }

cmake --build "$BLD" --target install
cmake --build "$BLD" --target units_z3
# expr.neg (units_z3.cpp:66) compares Z3's simplifier output syntactically and
# fails with Homebrew Z3 5.1.0 in the main build too; everything else must pass.
"$BLD/units/units_z3" --test-case-exclude=expr.neg
if grep -q '^YICES2_LIBRARY:FILEPATH=/' "$BLD/CMakeCache.txt"; then
  cmake --build "$BLD" --target units_yices2
  "$BLD/units/units_yices2"
fi
echo "BUILD-CLAM OK"
