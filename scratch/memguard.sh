#!/usr/bin/env bash
# Memory guard: kills runaway seahorn processes before they exhaust the
# machine's memory (24 GB here). On 2026-12-16 three opsem RUN lines that
# printed a huge unsat core grew without bound under lit's 10 parallel
# workers and took 70+ GB together, and the Mac had to be restarted.
#
# Usage: bash scratch/memguard.sh LOG [PER_MB] [TOTAL_MB] &
#        ...; kill $!
# Every second: a seahorn process over PER_MB (default 3072) resident is
# killed; while all seahorn processes together are over TOTAL_MB (default
# 12288), the largest is killed. Each kill appends a line to LOG:
#   KILLED pid N MB (per-process|total) command...
# A killed test fails or loses its answer, so the run that started the
# guard must report LOG's lines (verify_all: the memguard row).
# MEMGUARD_ONLY=REGEX: only seahorn executables whose path matches REGEX
# (e.g. /build-wt5/), so a run made while another guarded run is going
# (verify_all) never kills, unlogged there, a process of that run.
log=$1
per_kb=$(( ${2:-3072} * 1024 ))
total_kb=$(( ${3:-12288} * 1024 ))
: >> "$log"
kill_one() { # PID RSS_KB WHY
  local args
  args=$(ps -o args= -p "$1" 2>/dev/null | cut -c1-400)
  kill -9 "$1" 2>/dev/null &&
    echo "KILLED $1 $(( $2 / 1024 )) MB ($3) $args" >> "$log"
}
while sleep 1; do
  # -- pid and resident KB of every seahorn process, largest first
  procs=$(ps -axo pid=,rss=,comm= | awk -v only="${MEMGUARD_ONLY:-}" \
            '$3 ~ /(^|\/)seahorn$/ && (only == "" || $3 ~ only) {print $1, $2}' \
            | sort -k2 -nr)
  [ -z "$procs" ] && continue
  total=0
  while read -r pid rss; do
    if [ "$rss" -gt "$per_kb" ]; then
      kill_one "$pid" "$rss" per-process
    else
      total=$(( total + rss ))
    fi
  done <<< "$procs"
  # -- over the total: kill the largest survivors until under it
  while [ "$total" -gt "$total_kb" ]; do
    read -r pid rss <<< "$(ps -axo pid=,rss=,comm= \
      | awk -v only="${MEMGUARD_ONLY:-}" \
            '$3 ~ /(^|\/)seahorn$/ && (only == "" || $3 ~ only) {print $1, $2}' | sort -k2 -nr | head -1)"
    [ -z "$pid" ] && break
    kill_one "$pid" "$rss" total
    total=$(( total - rss ))
  done
done
