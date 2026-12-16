#!/bin/sh
# expect: 1
# The first observation reports null. That is a report with no value, not an absent report, and
# the selector says so with its own outcome and exit code instead of letting a caller treat the
# two the same way.
set -eu
scratch=$(mktemp -d "${TMPDIR:-/tmp}/realm-projection-skill-XXXXXX")
trap 'rm -rf "$scratch"' EXIT INT TERM
printf '{"observations":[{"value":null,"unit":"c"},{"value":7}],"source":"usgs"}' \
  > "$scratch/doc.json"
realm project "$scratch/doc.json" --path '$.observations[0].value' || status=$?
echo "--- and a member that is genuinely absent:"
realm project "$scratch/doc.json" --path '$.observations[0].humidity' || true
exit "${status:-0}"
