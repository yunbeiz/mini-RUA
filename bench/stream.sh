#!/bin/bash
# A test stream with memory: no practice episodes. The memory file starts empty. Each wave runs the
# next episode of every set with the memory as it stands, then the model reviews the episodes it
# just did and rewrites the file, so what it learns on one task is there for the next.
#
#   bench/stream.sh <out> <memory file> <model> <set[:env.sh]>... [-- options for bench.run]
#
# A set may name a shell file to source first (a benchmark fork that needs its own environment).
# WAVES=10 episodes per set by default. BLIND=1 keeps the benchmark's verdict from the reviewer:
# then the model learns only from what it saw, as a robot does when nobody tells it how it went.
set -u
out=$1; memory=$2; model=$3; shift 3
sets=(); while [ $# -gt 0 ] && [ "$1" != "--" ]; do sets+=("$1"); shift; done
[ $# -gt 0 ] && shift
cd "$(dirname "$0")/.." && mkdir -p "$out" "$(dirname "$memory")"
for wave in $(seq 0 $((${WAVES:-10} - 1))); do
  touch "$out/.wave"
  [ -f "$memory" ] && cp "$memory" "$out/memory-read-in-wave-$wave.md"
  for item in "${sets[@]}"; do
    name=${item%%:*}; env=${item#*:}; [ "$env" = "$item" ] && env=
    ( [ -n "$env" ] && source "$env"
      python -m bench.run --model "$model" --set "$name" --index "$wave" --workers 1 --memory "$memory" \
        --out "$out/${name#*-}" "$@" >> "$out/${name#*-}.log" 2>&1 ) &
  done
  wait
  new=$(find "$out" -name result.json -newer "$out/.wave" -exec dirname {} \; | sort)
  [ -n "$new" ] && python -m bench.reflect $new --model "$model" --memory "$memory" ${BLIND:+--blind} >> "$out/memory.log" 2>&1
done
echo STREAM_DONE >> "$out/memory.log"
