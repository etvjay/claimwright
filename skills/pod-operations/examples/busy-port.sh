#!/bin/sh
# The same check while another process holds the node's RPC port: the node cannot
# start, and the command says so instead of reporting a node it does not have.
set -u
: "${REALM:=realm}"
python3 - <<'PY' &
import socket, time
held = socket.socket()
held.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
held.bind(("127.0.0.1", 36658))
held.listen(1)
print("holding 127.0.0.1:36658", flush=True)
time.sleep(40)
PY
holder=$!
sleep 1
"$REALM" dev --check
status=$?
kill "$holder" 2>/dev/null
exit "$status"
