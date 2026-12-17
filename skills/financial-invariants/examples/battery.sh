#!/bin/sh
# expect: 0
# Run the failure battery: six ways the ledger is asked to do something it must not, each asserted
# on the refusal it produces. Only the tally is printed, so the quote in SKILL.md is stable.
set -eu
CALLER=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$CALLER/../../.." && pwd)
TOOLS="${REALM_HOME:-$HOME/.realm}/toolchain/gno-v1.9.0"
cd "$REPO/finance_ledger"
GNOROOT="$TOOLS/gno-src" "$TOOLS/gno_linux_amd64" test -root-dir "$TOOLS/gno-src" -v \
  -run TestFinanceBattery . 2>&1 | grep -E "^FINANCE "
