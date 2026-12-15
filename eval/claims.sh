#!/bin/sh
# claims.sh <which> — compare one published claim with what the code and the record show.
# Each mode prints both sides, so the disagreement itself is the read.
set -eu
REPO=$(cd "$(dirname "$0")/.." && pwd)
which=${1:?usage: claims.sh readme-auth|clean-clone|prepare-feed}

case "$which" in
  readme-auth)
    if grep -qF "None of the realms has" "$REPO/README.md" &&
       grep -qF "unauthorized fulfiller" "$REPO/evidence_gateway/evidence.gno"; then
      echo "README claims: $(grep -nF 'None of the realms has' "$REPO/README.md")"
      echo "code holds:    $(grep -nF 'unauthorized fulfiller' "$REPO/evidence_gateway/evidence.gno")"
      exit 1
    fi
    echo "README makes no standing claim that every realm lacks authorization"
    ;;
  clean-clone)
    if grep -qF "rebuild have not been tested" "$REPO/README.md" &&
       grep -qF "GATES 6/6" "reads/rebuild-gates.txt" 2>/dev/null; then
      echo "README claims: $(grep -nF 'rebuild have not been tested' "$REPO/README.md")"
      echo "rebuild read:  $(grep -m1 -F 'GATES 6/6' reads/rebuild-gates.txt)"
      exit 1
    fi
    echo "README's reproducibility claim agrees with the rebuild read"
    ;;
  prepare-feed)
    if grep -qF 'prepare([SOURCE], [fetch_source(SOURCE)]' "$REPO/evidence_worker.py"; then
      echo "worker --prepare is fixed to one feed:"
      grep -nF 'prepare([SOURCE], [fetch_source(SOURCE)]' "$REPO/evidence_worker.py"
      echo "second allowlisted feed: $(grep -nF 'SOURCE_M25 =' "$REPO/evidence_worker.py")"
      exit 1
    fi
    echo "worker --prepare accepts the feed it is asked for"
    ;;
  *) echo "unknown claim: $which"; exit 2 ;;
esac
