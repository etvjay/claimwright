#!/bin/sh
# expect: 0
# Three windows went by while the keeper was down. The due window is submitted and every empty
# window is named, because a gap that is only missing from a log is a gap nobody can price.
set -eu
CALLER=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$CALLER/../../.." && pwd)
python3 "$REPO/keeper.py" --interval 60 --now 1797334680 --since 1797334500
