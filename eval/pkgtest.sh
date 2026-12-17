#!/bin/sh
# pkgtest.sh <package> <TestName>... — run one package's own Gno tests and require each named
# test to pass. A battery case proves the chain behaves; this proves the package's own suite
# carries the rule, which is the thing a later change breaks first and silently.
set -eu
REPO=$(cd "$(dirname "$0")/.." && pwd)
TOOLS=$(python3 -c "import sys; sys.path.insert(0, '$REPO'); import setup; print(setup.TOOLS)")
GNO=$TOOLS/gno_linux_amd64
[ -x "$GNO" ] || { echo "missing toolchain: $GNO (run: python3 setup.py)"; exit 1; }
package=${1:?usage: pkgtest.sh <package> <TestName>...}
[ $# -gt 1 ] || { echo "usage: pkgtest.sh <package> <TestName>..."; exit 2; }
shift
out=$(cd "$REPO/$package" && GNOROOT="$TOOLS/gno-src" "$GNO" test -root-dir "$TOOLS/gno-src" -v . 2>&1) || {
  echo "gno test failed in $package:"
  echo "$out" | tail -20
  exit 1
}
echo "gno test in $package:"
echo "$out" | grep -E '^(--- (PASS|FAIL)|ok |FAIL)' || true
for name in "$@"; do
  if ! echo "$out" | grep -q -- "--- PASS: $name"; then
    echo "no passing test named $name in $package"
    exit 1
  fi
  echo "--- PASS: $name"
done
