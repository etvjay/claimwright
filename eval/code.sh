#!/bin/sh
# code.sh <path> <pattern>... — a fresh read of the artefact itself, not a collected run.
# Prints the line number and text of each pattern it finds.
set -eu
file=$1
shift
[ -f "$file" ] || { echo "missing file: $file"; exit 1; }
for pattern in "$@"; do
  if ! grep -qF -- "$pattern" "$file"; then
    echo "not found in $file: $pattern"
    exit 1
  fi
  grep -m1 -nF -- "$pattern" "$file"
done
