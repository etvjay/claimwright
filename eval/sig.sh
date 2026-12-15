#!/bin/sh
# sig.sh — every criteria document quotes a signature the code actually has.
#
# The criteria are the rubric, so a rubric naming a signature that does not exist sends a
# reader to code that cannot satisfy it. This compares the shipped declarations with the
# declarations each document quotes: a document whose quote is missing from the shipped
# line fails, and the printed pair is the read.
set -eu
status=0

compare() {
  doc=$1
  quoted=$2
  shipped=$(grep -m1 -F "$quoted" ../evidence_gateway/evidence.gno || true)
  if [ -n "$shipped" ]; then
    echo "ok: $doc quotes a shipped declaration: $(echo "$shipped" | cut -c1-90)"
  else
    echo "stale: $doc quotes [$quoted], which is not in ../evidence_gateway/evidence.gno"
    status=1
  fi
}

compare AUTH_CRITERIA.md "func Request(cur realm, fulfiller string, deadlineBlocks int)"
compare AUTH_CRITERIA.md "func Fulfill(cur realm,"
compare COMPOSE_CRITERIA.md "func RequestFromRealm(cur realm, fulfiller string, deadlineBlocks int)"
compare ADAPTER_CRITERIA.md "func Request(cur realm, key string, source string, fulfiller string, deadlineBlocks int)"
compare CITATION_CRITERIA.md "func Request(cur realm, key string, sources string, fulfiller string, deadlineBlocks int)"

echo "--- shipped declarations:"
grep -nE "^func (Request|RequestFromRealm|Fulfill|Status)\(" ../evidence_gateway/evidence.gno
exit $status
