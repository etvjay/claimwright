#!/bin/sh
# expect: 1
# Two sources the worker must not fetch: a host outside the prefix, and an allowlisted path long
# enough to fail the 200-character bound. Both are refused before any request is made. The script
# exits 2 if either is accepted, so a weakened allowlist cannot pass as a working example.
set -eu
REPO=$(cd "$(dirname "$0")/../../.." && pwd)
cd "$REPO"
python3 - <<'PY'
import sys
sys.path.insert(0, ".")
import evidence_worker as worker

cases = [
    ("outside the prefix", "https://example.com/feed.json"),
    ("longer than 200 characters", worker.SOURCE_PREFIX + "v1.0/summary/" + "x" * 180),
]
refused = 0
for label, source in cases:
    try:
        worker.parse_sources(source)
    except worker.EvidenceError as error:
        print("refused: %s for a source %s" % (error, label))
        refused += 1
    else:
        print("accepted: a source %s" % label)
if refused != len(cases):
    print("the allowlist accepted a source it must refuse", file=sys.stderr)
    raise SystemExit(2)
raise SystemExit(1)
PY
