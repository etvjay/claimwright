#!/bin/sh
# Run the five application-system libraries verbosely and print one tally.
#
# The reasons are the point, so the read keeps the test names: a gate that says PASS for a library
# does not say which refusal carried it.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# The pinned release has one definition, in setup.py; a second copy here would drift on the
# next bump and the failure would read as a missing library rather than a stale path.
TOOLS=$(python3 -c "import sys; sys.path.insert(0, '$ROOT'); import setup; print(setup.TOOLS)")
GNO="$TOOLS/gno_linux_amd64"
SOURCE="$TOOLS/gno-src"
status=0
passed=0
for lib in approvals disputes evidence grants schedule; do
  printf '== libs/%s\n' "$lib"
  if ( cd "$ROOT/libs/$lib" && GNOROOT="$SOURCE" "$GNO" test -root-dir "$SOURCE" -v . 2>&1 ); then
    passed=$((passed + 1))
  else
    status=1
  fi
done
printf 'LIBS %d/5\n' "$passed"
exit "$status"
