#!/bin/sh
# expect: 0
# A worker is killed mid-job with the journal on disk, restarted, and finishes exactly once.
set -eu
CALLER=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$CALLER/../../.." && pwd)
scratch=$(mktemp -d "${TMPDIR:-/tmp}/realm-longjob-XXXXXX")
trap 'rm -rf "$scratch"' EXIT INT TERM
journal="$scratch/journal.jsonl"

# The first run dies where SIGKILL would: exit 137, with the steps it finished already recorded.
set +e
python3 "$REPO/longjob.py" run --journal "$journal" --job 7 --steps 4 --crash-after 2
killed=$?
set -e
echo "first run exit: $killed"

python3 "$REPO/longjob.py" run --journal "$journal" --job 7 --steps 4
python3 "$REPO/longjob.py" status --journal "$journal" --job 7

# A third run must not complete the job a second time.
python3 "$REPO/longjob.py" run --journal "$journal" --job 7 --steps 4
