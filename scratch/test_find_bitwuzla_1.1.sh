#!/usr/bin/env bash
# Plan step 1.1 (revised 2026-10-22 for smart detection): configure-only checks
# of SeaHorn's Bitwuzla detection (cmake/FindBitwuzla.cmake + the
# WITH_BITWUZLA/BITWUZLA_HOME block in CMakeLists.txt).
# Each case reconfigures the SAME throwaway build directory, in order, so the
# switch cases also test that a changed setting does not reuse a cached
# library. Every case sets all four knobs (BITWUZLA_HOME, Bitwuzla_ROOT,
# CMAKE_PREFIX_PATH, WITH_BITWUZLA) because -D values stay in the cache, and
# runs cmake without BITWUZLA_HOME, Bitwuzla_ROOT, PKG_CONFIG_PATH and
# CMAKE_PREFIX_PATH in the environment unless the case adds them.
# Nothing is compiled except the module's own link test.
# Usage: bash scratch/test_find_bitwuzla_1.1.sh
set -uo pipefail
URA=$(cd "$(dirname "$0")/.." && pwd)
SRC=$URA/seahorn
LLVM=/opt/homebrew/opt/llvm@18
BW=${BITWUZLA_HOME:-$HOME/opt/bitwuzla-0.9.1}
WORK=$(mktemp -d "${TMPDIR:-/tmp}/find-bitwuzla.XXXXXX")
BLD=$WORK/build
trap 'rm -rf "$WORK"' EXIT

# Fake prefixes:
#  static  - a static-only install
#  old     - a shared install whose bitwuzla.pc says 0.8.0
#  broken  - header, bitwuzla.pc 0.9.1, and a libbitwuzla.dylib without the API
#  libonly - the real library but no header
mkdir -p "$WORK/static/include" "$WORK/static/lib" "$WORK/old/include" \
  "$WORK/old/lib/pkgconfig" "$WORK/broken/include" "$WORK/broken/lib/pkgconfig" \
  "$WORK/libonly/lib"
cp -R "$BW/include/bitwuzla" "$WORK/static/include/"
cp -R "$BW/include/bitwuzla" "$WORK/old/include/"
cp -R "$BW/include/bitwuzla" "$WORK/broken/include/"
: > "$WORK/static/lib/libbitwuzla.a"
ln -s "$BW/lib/libbitwuzla.dylib" "$WORK/old/lib/libbitwuzla.dylib"
ln -s "$BW/lib/libbitwuzla.dylib" "$WORK/libonly/lib/libbitwuzla.dylib"
#  nopc    - the real header and library, but no bitwuzla.pc (added 2026-11-08)
mkdir -p "$WORK/nopc/include" "$WORK/nopc/lib"
cp -R "$BW/include/bitwuzla" "$WORK/nopc/include/"
ln -s "$BW/lib/libbitwuzla.dylib" "$WORK/nopc/lib/libbitwuzla.dylib"
# The old .pc points at its own prefix, so pkg-config's libdir hint leads there.
sed -e 's/^Version:.*/Version: 0.8.0/' -e "s|^prefix=.*|prefix=$WORK/old|" \
  "$BW/lib/pkgconfig/bitwuzla.pc" > "$WORK/old/lib/pkgconfig/bitwuzla.pc"
sed -e "s|^prefix=.*|prefix=$WORK/broken|" \
  "$BW/lib/pkgconfig/bitwuzla.pc" > "$WORK/broken/lib/pkgconfig/bitwuzla.pc"
echo 'int bitwuzla_placeholder(void) { return 0; }' |
  $LLVM/bin/clang -x c - -dynamiclib -o "$WORK/broken/lib/libbitwuzla.dylib"

# AUTO with nothing given must be off, unless this machine has a system-wide
# Bitwuzla (then those cases are skipped).
SYSTEM_BW=$( (env -u PKG_CONFIG_PATH pkg-config --variable=libdir bitwuzla 2>/dev/null
  ls /opt/homebrew/lib/libbitwuzla.* /usr/local/lib/libbitwuzla.* \
     /opt/local/lib/libbitwuzla.* /usr/lib/libbitwuzla.* 2>/dev/null) | head -1)
[ -n "$SYSTEM_BW" ] && echo "note: system-wide Bitwuzla at $SYSTEM_BW; skipping the 'nothing installed' cases"

fails=0 skipped=0
# check NAME EXPECT(on|off|fail) PATTERN [KNOB=VALUE | env:VAR=VALUE]...
#  KNOB is BITWUZLA_HOME, Bitwuzla_ROOT, CMAKE_PREFIX_PATH or WITH_BITWUZLA;
#  knobs not given are reset (empty, WITH_BITWUZLA=AUTO).
#  on/off: configure succeeds and -DWITH_BITWUZLA is / is not in build.ninja.
#  PATTERN (may be empty) must appear in the configure output.
check() {
  local name=$1 expect=$2 pattern=$3; shift 3
  local home="" root="" prefix="" mode=AUTO a
  local -a envs=()
  for a in "$@"; do
    case $a in
      env:*) envs+=("${a#env:}") ;;
      BITWUZLA_HOME=*) home=${a#*=} ;;
      Bitwuzla_ROOT=*) root=${a#*=} ;;
      CMAKE_PREFIX_PATH=*) prefix=${a#*=} ;;
      WITH_BITWUZLA=*) mode=${a#*=} ;;
      *) echo "bad argument $a" >&2; exit 2 ;;
    esac
  done
  local out rc enabled
  out=$(env -u BITWUZLA_HOME -u Bitwuzla_ROOT -u PKG_CONFIG_PATH -u CMAKE_PREFIX_PATH \
    ${envs[@]+"${envs[@]}"} \
    cmake -S "$SRC" -B "$BLD" -GNinja \
    -DCMAKE_BUILD_TYPE=RelWithDebInfo \
    -DCMAKE_C_COMPILER=$LLVM/bin/clang -DCMAKE_CXX_COMPILER=$LLVM/bin/clang++ \
    -DCMAKE_CXX_FLAGS="-nostdinc++ -I$LLVM/include/c++/v1 -D_LIBCPP_ENABLE_CXX17_REMOVED_UNARY_BINARY_FUNCTION" \
    -DBOOST_ROOT=/opt/homebrew/opt/boost -DLLVM_DIR=$LLVM/lib/cmake/llvm \
    -DZ3_ROOT=/opt/homebrew/opt/z3 -DWITH_CLAM=OFF \
    -DBITWUZLA_HOME="$home" -DBitwuzla_ROOT="$root" \
    -DCMAKE_PREFIX_PATH="$prefix" -DWITH_BITWUZLA="$mode" 2>&1)
  rc=$?
  enabled=no
  [ $rc -eq 0 ] && grep -q -- '-DWITH_BITWUZLA' "$BLD/build.ninja" && enabled=yes
  local verdict=PASS
  case $expect in
    on)   [ $rc -eq 0 ] && [ $enabled = yes ] || verdict=FAIL ;;
    off)  [ $rc -eq 0 ] && [ $enabled = no ]  || verdict=FAIL ;;
    fail) [ $rc -ne 0 ] || verdict=FAIL ;;
  esac
  if [ -n "$pattern" ] && ! grep -qF -- "$pattern" <<<"$out"; then verdict=FAIL; fi
  [ $verdict = FAIL ] && { fails=$((fails+1)); printf '%s\n' "$out" | grep -i -A3 bitwuzla; }
  printf '%-4s %-40s exit=%d WITH_BITWUZLA=%-3s %s\n' "$verdict" "$name" "$rc" "$enabled" \
    "$(grep -E 'Found Bitwuzla library|Could NOT find Bitwuzla|Ignoring|disabled|must be AUTO' <<<"$out" \
       | head -1 | sed -e 's/^ *//' -e "s|$WORK|\$WORK|g" | cut -c1-120)"
}
# skip_if_system NAME: true (and counts a skip) when a system Bitwuzla exists
skip_if_system() {
  [ -z "$SYSTEM_BW" ] && return 1
  printf 'SKIP %s\n' "$1"; skipped=$((skipped+1)); return 0
}

echo "== BITWUZLA_HOME: only that installation, and required (the 1.1 behaviour)"
skip_if_system "AUTO, nothing installed" ||
check "AUTO, nothing installed"            off  "Bitwuzla support disabled (none usable found"
check "BITWUZLA_HOME=0.9.1"                on   "Found Bitwuzla library: $BW/lib/libbitwuzla.dylib (version 0.9.1)" \
      BITWUZLA_HOME="$BW"
check "switch to missing prefix"           fail "Could NOT find Bitwuzla" \
      BITWUZLA_HOME="$WORK/nonexistent"
check "missing prefix, other install found" fail "Could NOT find Bitwuzla" \
      BITWUZLA_HOME="$WORK/nonexistent" CMAKE_PREFIX_PATH="$BW"
check "switch back to 0.9.1"               on   "version 0.9.1" BITWUZLA_HOME="$BW"
check "static-only prefix"                 fail "Ignoring static" BITWUZLA_HOME="$WORK/static"
check "prefix reporting 0.8.0"             fail "0.8.0" BITWUZLA_HOME="$WORK/old"
check "library that does not link"         fail "does not compile and link" \
      BITWUZLA_HOME="$WORK/broken"
check "no bitwuzla.pc: version from library" on "version 0.9.1" \
      BITWUZLA_HOME="$WORK/nopc"
skip_if_system "BITWUZLA_HOME cleared" ||
check "BITWUZLA_HOME cleared"              off  "Bitwuzla support disabled (none usable found"
check "env BITWUZLA_HOME=0.9.1"            on   "Found Bitwuzla library: $BW/lib/libbitwuzla.dylib" \
      env:BITWUZLA_HOME="$BW"
check "env BITWUZLA_HOME missing"          fail "Could NOT find Bitwuzla" \
      env:BITWUZLA_HOME="$WORK/nonexistent" CMAKE_PREFIX_PATH="$BW"
check "setting beats env BITWUZLA_HOME"    on   "version 0.9.1" \
      BITWUZLA_HOME="$BW" env:BITWUZLA_HOME="$WORK/old"

echo "== AUTO search: Bitwuzla_ROOT, CMAKE_PREFIX_PATH, pkg-config"
check "Bitwuzla_ROOT"                      on   "Found Bitwuzla library: $BW/lib/libbitwuzla.dylib" \
      Bitwuzla_ROOT="$BW"
check "env Bitwuzla_ROOT"                  on   "Found Bitwuzla library: $BW/lib/libbitwuzla.dylib" \
      env:Bitwuzla_ROOT="$BW"
check "CMAKE_PREFIX_PATH"                  on   "Found Bitwuzla library: $BW/lib/libbitwuzla.dylib" \
      CMAKE_PREFIX_PATH="$BW"
check "pkg-config (PKG_CONFIG_PATH)"       on   "Found Bitwuzla library: $BW/lib/libbitwuzla.dylib" \
      env:PKG_CONFIG_PATH="$BW/lib/pkgconfig"
check "BITWUZLA_HOME beats Bitwuzla_ROOT"  on   "version 0.9.1" \
      BITWUZLA_HOME="$BW" Bitwuzla_ROOT="$WORK/old"
check "Bitwuzla_ROOT beats pkg-config"     on   "version 0.9.1" \
      Bitwuzla_ROOT="$BW" env:PKG_CONFIG_PATH="$WORK/old/lib/pkgconfig"
check "first found is checked, no fallback" off "0.8.0" \
      Bitwuzla_ROOT="$WORK/old" CMAKE_PREFIX_PATH="$BW"

echo "== AUTO: unusable installations are reported and skipped"
check "AUTO, static only"                  off  "Ignoring static" Bitwuzla_ROOT="$WORK/static"
check "AUTO, library that does not link"   off  "does not compile and link" \
      Bitwuzla_ROOT="$WORK/broken"
check "AUTO, library without its header"   off  "missing: BITWUZLA_INCLUDE_DIR" \
      Bitwuzla_ROOT="$WORK/libonly" CMAKE_PREFIX_PATH="$BW"

echo "== WITH_BITWUZLA"
skip_if_system "ON, nothing installed" ||
check "ON, nothing installed"              fail "Could NOT find Bitwuzla" WITH_BITWUZLA=ON
check "ON (lower case) with Bitwuzla_ROOT" on   "version 0.9.1" \
      WITH_BITWUZLA=on Bitwuzla_ROOT="$BW"
check "OFF wins over BITWUZLA_HOME"        off  "Bitwuzla support disabled (WITH_BITWUZLA=OFF)" \
      WITH_BITWUZLA=OFF BITWUZLA_HOME="$BW"
check "invalid value"                      fail "WITH_BITWUZLA must be AUTO, ON or OFF" \
      WITH_BITWUZLA=maybe
grep -E '^(WITH_BITWUZLA|BITWUZLA_|_BITWUZLA)' "$BLD/CMakeCache.txt" | sed -e 's/^/  cache: /' -e "s|$WORK|\$WORK|g"

[ $fails -eq 0 ] && echo "ALL PASS ($skipped skipped)" || { echo "$fails FAILED ($skipped skipped)"; exit 1; }
