#!/bin/sh
# artefact.sh — the score names the bytes it graded, and the name still resolves.
set -eu
REPO=$(cd "$(dirname "$0")/.." && pwd)
head=$(git -C "$REPO" rev-parse HEAD)
recomputed=$(git -C "$REPO" ls-tree -r HEAD | awk -F'\t' '$2 !~ /^eval\//' | sha256sum | cut -d' ' -f1)
[ "$recomputed" = "$EVAL_ARTEFACT_SHA256" ] || {
  echo "recomputed tree digest $recomputed != recorded $EVAL_ARTEFACT_SHA256"
  exit 1
}
echo "recorded at commit $EVAL_COMMIT; HEAD is $head"
echo "recomputed sha256(product tree, eval/ excluded) = $recomputed"
echo "recorded artefact_sha256                       = $EVAL_ARTEFACT_SHA256"
