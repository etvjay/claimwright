#!/bin/sh
# absent.sh <path> <pattern>... — a claim of absence needs its count printed, or it is a hope.
set -eu
file=$1
shift
[ -f "$file" ] || { echo "missing file: $file"; exit 1; }
for pattern in "$@"; do
  count=$(grep -cF -- "$pattern" "$file" || true)
  echo "$file: $count occurrence(s) of [$pattern]"
  if [ "$count" != 0 ]; then
    grep -nF -- "$pattern" "$file" | head -3
    exit 1
  fi
done
