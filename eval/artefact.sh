#!/bin/sh
# artefact.sh — the score names the bytes it graded, and the name still resolves.
set -eu
REPO=$(cd "$(dirname "$0")/.." && pwd)
head=$(git -C "$REPO" rev-parse HEAD)
[ "$head" = "$EVAL_COMMIT" ] || {
  echo "HEAD is $head but the run is for $EVAL_COMMIT; the artefact moved"
  exit 1
}
recomputed=$(git -C "$REPO" ls-tree -r HEAD | sha256sum | cut -d' ' -f1)
[ "$recomputed" = "$EVAL_ARTEFACT_SHA256" ] || {
  echo "recomputed tree digest $recomputed != recorded $EVAL_ARTEFACT_SHA256"
  exit 1
}
echo "commit $head"
echo "recomputed sha256(git ls-tree -r HEAD) = $recomputed"
echo "recorded artefact_sha256             = $EVAL_ARTEFACT_SHA256"
