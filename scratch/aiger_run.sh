#!/usr/bin/env bash
# Plan 3.5: BUILD/run-aiger, the installed SeaHorn of build tree BUILD
# (default build) linked against a Bitwuzla built with AIGER
# ($BITWUZLA_AIGER, default ~/opt/bitwuzla-0.9.1-aiger: the same 0.9.1 and
# configuration plus meson option aiger). macOS drops DYLD_LIBRARY_PATH when
# sea's /usr/bin/env or lit's /bin/sh start a program, so instead bin/seahorn
# (and units/units_bitwuzla, as units_bitwuzla-aiger) are copies whose
# reference to libbitwuzla is changed with install_name_tool; everything
# else in run-aiger links to run. sea finds its programs next to itself, so
# run-aiger/bin/sea runs the copy. Run again after every build.
#
# Usage: bash scratch/aiger_run.sh [BUILD]
set -euo pipefail
BUILDS=${SEAHORN_BUILDS:-$HOME/builds/seahorn}
B=$BUILDS/${1:-build}
AIG=${BITWUZLA_AIGER:-$HOME/opt/bitwuzla-0.9.1-aiger}
R=$B/run-aiger
lib() { otool -L "$1" | awk '/libbitwuzla\.[0-9]*\.?dylib/ {print $1; exit}'; }
old=$(lib "$B/run/bin/seahorn")
[ -n "$old" ] || { echo "aiger_run: $B/run/bin/seahorn does not link libbitwuzla" >&2; exit 1; }
new=$AIG/lib/$(basename "$old")
[ -f "$new" ] || { echo "aiger_run: no $new" >&2; exit 1; }
mkdir -p "$R/bin"
for d in lib share include; do [ -e "$B/run/$d" ] && ln -sfn "$B/run/$d" "$R/$d"; done
for f in "$B"/run/bin/*; do
  n=$(basename "$f")
  [ "$n" = seahorn ] || ln -sfn "$f" "$R/bin/$n"
done
patch() { # SRC DST
  cp -f "$1" "$2"
  install_name_tool -change "$old" "$new" "$2" 2>/dev/null
  codesign -f -s - "$2" 2>/dev/null
  [ "$(lib "$2")" = "$new" ] || { echo "aiger_run: $2 still links $(lib "$2")" >&2; exit 1; }
}
patch "$B/run/bin/seahorn" "$R/bin/seahorn"
[ -x "$B/units/units_bitwuzla" ] && patch "$B/units/units_bitwuzla" "$B/units/units_bitwuzla-aiger"
echo "aiger_run: $R/bin/seahorn links $new"
