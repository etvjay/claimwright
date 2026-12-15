#!/bin/sh
# read.sh <read name> <pattern>... — pass only if a collected read belongs to the commit
# under test and holds every pattern. Prints the lines that carry them, so the verdict
# carries its evidence rather than a claim about it.
set -eu
name=$1
shift
file="reads/$name.txt"
[ -f "$file" ] || { echo "missing read: $file (run: python3 eval/collect.py)"; exit 1; }
grep -qxF "# commit: $EVAL_COMMIT" "$file" || {
  echo "stale read: $file was not collected at $EVAL_COMMIT"
  sed -n '1,2p' "$file"
  exit 1
}
echo "read $file from $EVAL_COMMIT (artefact $EVAL_ARTEFACT_SHA256)"
for pattern in "$@"; do
  if ! grep -qF -- "$pattern" "$file"; then
    echo "read does not contain: $pattern"
    echo "--- what the read does contain (tail):"
    tail -15 "$file"
    exit 1
  fi
  grep -m1 -F -- "$pattern" "$file"
done
