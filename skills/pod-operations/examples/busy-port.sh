#!/bin/sh
# expect: 1
# The same check while another process holds the node's RPC port: the node cannot bind, and the
# command says so instead of reporting a node it does not have.
set -u
: "${REALM:=realm}"
scratch=$(mktemp -d "${TMPDIR:-/tmp}/realm-pod-skill-XXXXXX")
trap 'rm -rf "$scratch"' EXIT INT TERM
cd "$scratch"
"$REALM" init demo >/dev/null 2>&1
cd demo
python3 - <<'PY' &
import socket, time
held = socket.socket()
held.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
held.bind(("127.0.0.1", 36658))
held.listen(1)
print("holding 127.0.0.1:36658", flush=True)
time.sleep(60)
PY
holder=$!
sleep 1
"$REALM" dev --check
status=$?
kill "$holder" 2>/dev/null
exit "$status"
