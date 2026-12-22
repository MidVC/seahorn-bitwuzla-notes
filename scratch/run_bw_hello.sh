#!/usr/bin/env bash
set -euo pipefail

scratch_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
bitwuzla_prefix="${BITWUZLA_HOME:-$HOME/opt/bitwuzla-0.9.1}"
compiler="${CXX:-/opt/homebrew/opt/llvm@18/bin/clang++}"

"$compiler" -std=c++17 -Wall -Wextra -Werror \
  -I"$bitwuzla_prefix/include" "$scratch_dir/bw_hello.cpp" \
  -L"$bitwuzla_prefix/lib" -Wl,-rpath,"$bitwuzla_prefix/lib" \
  -lbitwuzla -o "$scratch_dir/bw_hello"

actual_output="$("$scratch_dir/bw_hello")"
printf '%s\n' "$actual_output"
if [[ "$actual_output" != $'sat\nx = #b11111111' ]]; then
  printf '%s\n' 'Unexpected Bitwuzla smoke-test output' >&2
  exit 1
fi
