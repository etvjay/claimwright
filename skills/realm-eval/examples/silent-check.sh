#!/bin/sh
# expect: 1
# The same rubric with a check that proves its point by exit code alone: `true` passes and prints
# nothing, so there is no read, so there is no pass. The score stays at 0.00 and the run exits 1.
set -eu
scratch=$(mktemp -d "${TMPDIR:-/tmp}/realm-eval-skill-XXXXXX")
trap 'rm -rf "$scratch"' EXIT INT TERM
mkdir -p "$scratch/eval/reads"
cat > "$scratch/eval/criteria.json" <<'JSON'
{
  "version": 1,
  "groups": [{"id": "behaviour", "title": "Behaviour from the entry point", "weight": 100}],
  "criteria": [
    {
      "id": "B1",
      "group": "behaviour",
      "title": "The realm's own tests pass",
      "check": "true",
      "read": "reads/B1.txt"
    }
  ]
}
JSON
cd "$scratch"
realm eval || status=$?
echo "--- what the run recorded as its read:"
tail -1 eval/reads/B1.txt
exit "${status:-0}"
