#!/bin/sh
# The demo: request, worker, an accepted result, one rejected case, and the evidence bundle.
#
# Every line here is a real command against a disposable local chain; nothing is narrated that the
# machine did not do. The transcript beside this script is the output of running it, captured with
# `script -q -c 'sh demo/run.sh' demo/transcript.txt`.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="${TMPDIR:-/tmp}/realm-demo"
rm -rf "$WORK" && mkdir -p "$WORK"
step() { printf '\n===== %s\n' "$1"; }

step "1. the environment this runs in"
cd "$ROOT" && PYTHONPATH="$ROOT" python3 -m realm --version
PYTHONPATH="$ROOT" python3 -m realm doctor | sed -n '1,6p'

step "2. a project, scaffolded from the catalogue"
cd "$WORK" && PYTHONPATH="$ROOT" python3 -m realm init service-agreement --pattern agreement \
  | tail -3
ls service-agreement

step "3. request, worker, accepted result, one rejected case: the project's own four gates"
cd "$WORK/service-agreement" && PYTHONPATH="$ROOT" python3 -m realm test 2>&1 \
  | grep -E "GATE |GATES "

step "4. the same primitives on the evidence battery, one case at a time"
cd "$ROOT" && python3 run_evidence.py --fixture 2>&1 \
  | grep -E "CASE (request-records-authorization|authorized-fulfillment-accepted|mismatch-disputed|duplicate-rejected|late-result-rejected|citation-quote-rejected-on-chain) |CASES "

step "5. a rejected case leaves a bundle you can replay"
# A failure, deliberately introduced and honestly labelled: the fixtures are gone, so the chain gate
# refuses the worker's report. What matters is that the refusal is recorded as a bundle rather than as
# a line in a log that scrolls away.
rm -rf "$WORK/broken" && cp -r "$WORK/service-agreement" "$WORK/broken"
rm -f "$WORK"/broken/fixtures/*.json
cd "$WORK/broken" && PYTHONPATH="$ROOT" python3 -m realm test 2>&1 | grep -E "GATE |GATES |replay bundle" || true
BUNDLE=$(ls -t "$WORK"/broken/.realm/bundles/*.json 2>/dev/null | head -1)
if [ -n "$BUNDLE" ]; then
  python3 - "$BUNDLE" <<'PY'
import json, sys, pathlib
bundle = json.loads(pathlib.Path(sys.argv[1]).read_text())
print("bundle:", pathlib.Path(sys.argv[1]).name)
for key in sorted(bundle):
    value = bundle[key]
    if isinstance(value, dict):
        print(f"  {key}: {len(value)} field(s)")
    else:
        print(f"  {key}: {value}")
PY
else
  echo "no bundle was written; a failure that leaves no record is the thing this repository refuses"
fi
