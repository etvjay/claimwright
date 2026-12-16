#!/bin/sh
# expect: 0
# Scaffold the starter and run its own gates. The realm's unit test drives the whole lifecycle:
# a request, an acceptance by the named fulfiller, a rejection by a different caller, and a
# duplicate key refused on chain.
set -eu
: "${REALM:=realm}"
scratch=$(mktemp -d "${TMPDIR:-/tmp}/realm-jobs-skill-XXXXXX")
trap 'rm -rf "$scratch"' EXIT INT TERM
cd "$scratch"
"$REALM" init demo >/dev/null 2>&1
cd demo
# Timings are stripped so the quoted output in the skill is the same on every machine.
"$REALM" test 2>&1 | grep -E '^(GATE|GATES) ' | sed 's/ (exit.*//'
