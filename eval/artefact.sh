#!/bin/sh
# artefact.sh — the score names the bytes it graded, and the name still resolves.
#
# The name is the product tree digest, recomputed here from HEAD by the same code that stamped the
# reads and the report. The commit is printed for orientation only: the record commit moves HEAD
# after the run, and a reader should be able to see that without it counting as a disagreement.
set -eu
REPO=$(cd "$(dirname "$0")/.." && pwd)
recomputed=$(python3 "$REPO/eval/treedigest.py")
[ "$recomputed" = "$EVAL_ARTEFACT_SHA256" ] || {
  echo "recomputed tree digest $recomputed != recorded $EVAL_ARTEFACT_SHA256"
  exit 1
}
echo "recomputed sha256(product tree, eval/ excluded) = $recomputed"
echo "recorded artefact_sha256                       = $EVAL_ARTEFACT_SHA256"
echo "the graded tree is this tree; it was collected at commit $EVAL_COMMIT, HEAD is $(git -C "$REPO" rev-parse HEAD)"
