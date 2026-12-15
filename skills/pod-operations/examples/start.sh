#!/bin/sh
# Start the local node in one process, report what it exposed, stop it.
# Run from a scaffolded project directory; `realm` must be on PATH, or set REALM.
set -e
: "${REALM:=realm}"
"$REALM" dev --check
