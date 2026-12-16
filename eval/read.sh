#!/bin/sh
# read.sh <read name> <pattern>... — pass only if a collected read belongs to the product tree
# under test and holds every pattern. Prints the lines that carry them, so the verdict carries
# its evidence rather than a claim about it.
#
# The guard recomputes the digest of HEAD's product tree and compares it with the read's own
# header. It is deliberately not the digest the report records: that value lives inside eval/ and
# would not move when a graded file changed, which would let a stale read pass. A commit that
# touches only eval/ leaves this digest alone, so committing a report cannot invalidate the reads
# that report cites; a commit that changes a graded file moves it and every read goes stale.
set -eu
name=$1
shift
file="reads/$name.txt"
[ -f "$file" ] || { echo "missing read: $file (run: python3 eval/collect.py)"; exit 1; }
repo=$(cd "$(dirname "$0")/.." && pwd)
current=$(python3 "$repo/eval/treedigest.py")
grep -qxF "# artefact: $current" "$file" || {
  recorded=$(sed -n 's/^# artefact: //p' "$file" | head -1)
  echo "stale read: $file was collected for artefact ${recorded:-unknown}, the tree under test is $current"
  sed -n '1,4p' "$file"
  exit 1
}
commit=$(sed -n 's/^# commit: //p' "$file" | head -1)
echo "read $file from artefact $current (collected at ${commit:-unknown})"
for pattern in "$@"; do
  if ! grep -qF -- "$pattern" "$file"; then
    echo "read does not contain: $pattern"
    echo "--- what the read does contain (tail):"
    tail -15 "$file"
    exit 1
  fi
  grep -m1 -F -- "$pattern" "$file"
done
