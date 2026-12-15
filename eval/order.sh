#!/bin/sh
# order.sh — criteria before code, checked as commit ancestry rather than as a promise.
#
# For each round: the commit that introduced the criteria document must be an ancestor of
# the commit that first introduced the feature marker the document governs. Both commits
# are printed, so the verdict can be re-checked.
set -eu
REPO=$(cd "$(dirname "$0")/.." && pwd)
status=0

check() {
  doc=$1
  path=$2
  marker=$3
  doc_commit=$(git -C "$REPO" log --reverse --diff-filter=A --format=%H -- "$doc" | head -1)
  marker_commit=$(git -C "$REPO" log -S"$marker" --format=%H -- "$path" | tail -1)
  if [ -z "$doc_commit" ] || [ -z "$marker_commit" ]; then
    echo "cannot resolve: $doc=$doc_commit marker=$marker_commit"
    status=1
    return
  fi
  if [ "$doc_commit" = "$marker_commit" ]; then
    echo "same commit: $doc and $marker in $path were committed together at $doc_commit"
  elif git -C "$REPO" merge-base --is-ancestor "$doc_commit" "$marker_commit"; then
    echo "ok: $doc $doc_commit precedes $marker in $path at $marker_commit"
  else
    echo "late: $doc ($doc_commit) was not committed before $marker in $path ($marker_commit)"
    status=1
  fi
}

check CRITERIA.md inference/inference.gno "score"
check EVIDENCE_CRITERIA.md evidence_gateway/evidence.gno "source_sha256"
check LIVE_CHAIN_CRITERIA.md live_gateway/live_gateway.gno "prompt"
check AUTH_CRITERIA.md evidence_gateway/evidence.gno "deadline_height"
check COMPOSE_CRITERIA.md evidence_gateway/evidence.gno "RequestFromRealm"
check ADAPTER_CRITERIA.md evidence_gateway/evidence.gno "window already requested"
check CITATION_CRITERIA.md evidence_gateway/evidence.gno "citation_count"
exit $status
