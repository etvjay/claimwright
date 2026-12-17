#!/bin/sh
# expect: 1
# The same project with the fulfiller check turned into dead code. Everything compiles, the
# happy path still works, and the suite fails on the one case that matters: a stranger must not
# be able to fulfil someone else's job.
set -eu
: "${REALM:=realm}"
scratch=$(mktemp -d "${TMPDIR:-/tmp}/realm-jobs-skill-XXXXXX")
trap 'rm -rf "$scratch"' EXIT INT TERM
cd "$scratch"
"$REALM" init demo >/dev/null 2>&1
cd demo
python3 - <<'PY'
import pathlib
source = pathlib.Path("agreement.gno")
text = source.read_text()
patched = text.replace("if caller != job.Fulfiller {",
                       "if caller == job.Fulfiller && false {", 1)
if patched == text:
    raise SystemExit("the fulfiller check was not where this example expected it")
source.write_text(patched)
PY
echo "the fulfiller check is now dead code:"
sed -n 's/.*\(if caller == job.Fulfiller && false {\)/patched: \1/p' agreement.gno
set +e
out=$("$REALM" test 2>&1)
status=$?
set -e
# The gate lines and the names of the tests that noticed. Timings and stack traces are left out
# because neither is stable between runs, and the point is which cases failed.
printf '%s\n' "$out" | grep -E "^GATE |^GATES " | sed 's/ (exit.*//'
printf '%s\n' "$out" | grep -o 'failed: "[^"]*"' | sed 's/failed: "//;s/"//' | head -3
exit "$status"
