#!/bin/sh
# expect: 0
# Select one value out of submitted JSON bytes and print the digest of both the input and the
# selected value, so a reader holding the same file can recompute the same answer.
set -eu
scratch=$(mktemp -d "${TMPDIR:-/tmp}/realm-projection-skill-XXXXXX")
trap 'rm -rf "$scratch"' EXIT INT TERM
printf '{"observations":[{"value":null,"unit":"c"},{"value":7}],"source":"usgs"}' \
  > "$scratch/doc.json"
realm project "$scratch/doc.json" --path '$.observations[1].value'
