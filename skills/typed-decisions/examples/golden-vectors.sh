#!/bin/sh
# expect: 0
# The golden vectors that pin the classifier, run in the pinned Gno VM from the shipped source.
# A reimplementation in Go or Python would prove the numbers, not that the realm computes them.
set -eu
REPO=$(cd "$(dirname "$0")/../../.." && pwd)
TOOLCHAIN=${REALM_HOME:-$HOME/.realm}/toolchain
GNO=$(ls "$TOOLCHAIN"/gno-*/gno_linux_amd64 2>/dev/null | head -1 || true)
if [ -z "$GNO" ] || [ ! -x "$GNO" ]; then
  echo "no pinned toolchain; run: realm doctor --provision" >&2
  exit 2
fi
SRC=$(dirname "$GNO")/gno-src

cd "$REPO/inference"
GNOROOT="$SRC" "$GNO" test -root-dir "$SRC" -v -run TestGoldenScores .
