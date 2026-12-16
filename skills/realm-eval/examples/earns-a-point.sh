#!/bin/sh
# expect: 0
# A rubric with one criterion whose check prints what it saw. The check exits 0 and leaves a
# non-empty read, so the criterion earns its weight: 100.00/100 at a named source.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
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
      "check": "echo 'ok  gno.land/r/demo  9 tests, exit 0'",
      "read": "reads/B1.txt"
    }
  ]
}
JSON
cd "$scratch"
realm eval
