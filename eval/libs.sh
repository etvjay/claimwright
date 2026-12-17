#!/bin/sh
# Run the five application-system libraries verbosely and print one tally.
#
# The reasons are the point, so the read keeps the test names: a gate that says PASS for a library
# does not say which refusal carried it.
set -u
REALM_HOME="${REALM_HOME:-$HOME/.realm}"
GNO="$REALM_HOME/toolchain/gno-v1.8.1/gno_linux_amd64"
SOURCE="$REALM_HOME/toolchain/gno-v1.8.1/gno-src"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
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
