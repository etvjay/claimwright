#!/bin/sh
# read.sh <read name> <pattern>... — pass only if a collected read belongs to the artefact
# under test and holds every pattern. Prints the lines that carry them, so the verdict
# carries its evidence rather than a claim about it.
#
# The guard is the product tree digest, not the commit sha. A record commit changes only
# eval/, which the digest already excludes, so committing the report cannot invalidate the
# reads the report cites. A change to a graded file does invalidate them, which is the point.
set -eu
name=$1
shift
file="reads/$name.txt"
[ -f "$file" ] || { echo "missing read: $file (run: python3 eval/collect.py)"; exit 1; }
grep -qxF "# artefact: $EVAL_ARTEFACT_SHA256" "$file" || {
  echo "stale read: $file was not collected for artefact $EVAL_ARTEFACT_SHA256"
  sed -n '1,3p' "$file"
  exit 1
}
commit=$(sed -n 's/^# commit: //p' "$file" | head -1)
echo "read $file from artefact $EVAL_ARTEFACT_SHA256 (collected at ${commit:-unknown})"
for pattern in "$@"; do
  if ! grep -qF -- "$pattern" "$file"; then
    echo "read does not contain: $pattern"
    echo "--- what the read does contain (tail):"
    tail -15 "$file"
    exit 1
  fi
  grep -m1 -F -- "$pattern" "$file"
done
