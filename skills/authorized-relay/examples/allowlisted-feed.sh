#!/bin/sh
# expect: 0
# A feed on the allowlist is validated against the clause: the worker checks the metadata, the
# generation time and each event, then computes the decision itself instead of trusting prose.
set -eu
REPO=$(cd "$(dirname "$0")/../../.." && pwd)
cd "$REPO"
python3 - <<'PY'
import json, sys, time
sys.path.insert(0, ".")
import evidence_worker as worker

now_ms = int(time.time() * 1000)
feed = {
    "type": "FeatureCollection",
    "metadata": {"url": worker.SOURCE, "status": 200, "generated": now_ms - 60_000, "count": 2},
    "features": [
        {"properties": {"mag": 5.9, "time": now_ms - 5_000}},
        {"properties": {"mag": 4.9, "time": now_ms - 10_000}},
    ],
}
raw = json.dumps(feed).encode()
facts = worker.validate_source(raw, worker.SOURCE, now_ms)
print("source ", worker.SOURCE)
print("allowed", worker.valid_source(worker.SOURCE))
print("facts  ", "events=%d" % facts["event_count"],
      "qualifying=%d" % facts["qualifying_count"],
      "maximum=%s" % facts["maximum_magnitude"],
      "decision=%s" % facts["decision"])
print("digest ", "sha256:" + worker.digest(raw))
PY
