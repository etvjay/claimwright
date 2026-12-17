#!/bin/sh
# expect: 1
# A result that arrives after the deadline is refused and recorded as a refusal, never as a
# completion - a late result that reads complete is the same lie as a crashed verifier reading as a
# verdict.
set -eu
CALLER=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$CALLER/../../.." && pwd)
scratch=$(mktemp -d "${TMPDIR:-/tmp}/realm-longjob-XXXXXX")
trap 'rm -rf "$scratch"' EXIT INT TERM
journal="$scratch/journal.jsonl"

python3 "$REPO/longjob.py" run --journal "$journal" --job 9 --steps 2 \
  --deadline-unix 100 --now 200
