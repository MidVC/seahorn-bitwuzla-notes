#!/usr/bin/env bash
# The main SeaHorn build: WITH_CLAM=OFF (as upstream CI), Bitwuzla on.
#
# Build trees live outside OneDrive, in $SEAHORN_BUILDS (default
# ~/builds/seahorn), since 2026-11-08: together they take about 6 GB, and
# OneDrive breaks ninja's log writes. The other scripts in scratch/ look for
# the trees there too; build_seahorn_clam.sh makes build-clam next to this one.
#
# Usage: bash scratch/build_seahorn.sh     # configure + build + install + units
set -euo pipefail

URA=$(cd "$(dirname "$0")/.." && pwd)
SRC=$URA/seahorn
BLD=${BLD:-${SEAHORN_BUILDS:-$HOME/builds/seahorn}/build}
LLVM=/opt/homebrew/opt/llvm@18
BW=${BITWUZLA_HOME:-$HOME/opt/bitwuzla-0.9.1}

# Without the libc++ flags, sea-dsa's Info.hh:90 fails: std::unary_function
# is removed in C++17 mode of LLVM 18's libc++. compile_commands.json is for
# VS Code's IntelliSense (URA/.vscode/settings.json).
cmake -S "$SRC" -B "$BLD" -GNinja \
  -DCMAKE_BUILD_TYPE=RelWithDebInfo \
  -DCMAKE_C_COMPILER=$LLVM/bin/clang \
  -DCMAKE_CXX_COMPILER=$LLVM/bin/clang++ \
  -DCMAKE_CXX_FLAGS="-nostdinc++ -I$LLVM/include/c++/v1 -D_LIBCPP_ENABLE_CXX17_REMOVED_UNARY_BINARY_FUNCTION" \
  -DBOOST_ROOT=/opt/homebrew/opt/boost \
  -DLLVM_DIR=$LLVM/lib/cmake/llvm \
  -DZ3_ROOT=/opt/homebrew/opt/z3 \
  -DCMAKE_INSTALL_PREFIX="$BLD/run" \
  -DBITWUZLA_HOME="$BW" \
  -DWITH_CLAM=OFF \
  -DCMAKE_EXPORT_COMPILE_COMMANDS=ON

cmake --build "$BLD" --target install
cmake --build "$BLD" --target units_bitwuzla
"$BLD/units/units_bitwuzla"
"$BLD/run/bin/seahorn" --version
echo "BUILD OK"
