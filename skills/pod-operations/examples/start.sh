#!/bin/sh
# expect: 0
# Scaffold a disposable project, start the local node in one process, report what it exposed,
# stop it, and remove the project. Runs from anywhere: the project is the script's own.
set -eu
: "${REALM:=realm}"
scratch=$(mktemp -d "${TMPDIR:-/tmp}/realm-pod-skill-XXXXXX")
trap 'rm -rf "$scratch"' EXIT INT TERM
cd "$scratch"
"$REALM" init demo >/dev/null 2>&1
cd demo
"$REALM" dev --check
