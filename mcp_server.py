"""A scoped MCP server over stdio: only the tools this capsule names, and a line for every call.

Start it the way any MCP client would (`python3 mcp_server.py` with the policy in the environment),
then send newline-delimited JSON-RPC. The allowlist comes from the capsule's `capabilities.tools`,
the capsule comes from `REALM_PROJECT`, and the log path comes from `REALM_TOOL_LOG` — all three are
set by the pod, so the server has no opinion of its own about what it may do.

`tools/list` shows only the permitted tools. A client cannot discover what it is not allowed to call,
which is the point: discovery is not a negotiation. `tools/call` on anything else returns a JSON-RPC
error naming the rule and the policy digest, and the same denial is appended to the log the pod reads.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from realm import tools as broker  # noqa: E402

NAME = "realm-scoped-mcp"
VERSION = "1.0.0"
DENIED = -32001


def _schema(entry):
    properties = {field: {"type": kind} for field, kind in entry["input"].items()}
    return {"type": "object", "properties": properties,
            "required": sorted(properties)}


def _policy_from_env():
    path = os.environ.get("REALM_TOOL_POLICY")
    if not path:
        raise SystemExit("REALM_TOOL_POLICY is not set: the server will not guess its own scope")
    return json.loads(Path(path).read_text())


def handle(message, broker_):
    method = message.get("method")
    ident = message.get("id")
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": ident, "result": {
            "protocolVersion": broker.MCP_PROTOCOL,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": NAME, "version": VERSION}}}
    if method in ("notifications/initialized", "initialized"):
        return None
    if method == "tools/list":
        listed = [{"name": name, "description": broker.REGISTRY[name]["description"],
                   "inputSchema": _schema(broker.REGISTRY[name])}
                  for name in sorted(broker_.allowed) if name in broker.REGISTRY]
        return {"jsonrpc": "2.0", "id": ident, "result": {"tools": listed}}
    if method == "tools/call":
        params = message.get("params") or {}
        name = params.get("name")
        outcome = broker_.call(name, params.get("arguments") or {})
        if outcome.get("ok"):
            return {"jsonrpc": "2.0", "id": ident, "result": {
                "content": [{"type": "text", "text": json.dumps(outcome["result"],
                                                                sort_keys=True)}],
                "isError": False}}
        if "denied" in outcome:
            refusal = outcome["denied"]
            return {"jsonrpc": "2.0", "id": ident, "error": {
                "code": DENIED, "message": f"{refusal['tool']} is not permitted: "
                                           f"{refusal['rule']}", "data": refusal}}
        return {"jsonrpc": "2.0", "id": ident, "result": {
            "content": [{"type": "text", "text": outcome["error"]["message"]}],
            "isError": True}}
    return {"jsonrpc": "2.0", "id": ident,
            "error": {"code": -32601, "message": f"unknown method: {method}"}}


def main():
    policy = _policy_from_env()
    capsule_dir = os.environ.get("REALM_PROJECT")
    log_path = os.environ.get("REALM_TOOL_LOG")
    broker_ = broker.Broker(policy, capsule_dir=capsule_dir, log_path=log_path)
    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            message = json.loads(raw)
        except json.JSONDecodeError:
            reply = {"jsonrpc": "2.0", "id": None,
                     "error": {"code": -32700, "message": "the line is not JSON"}}
        else:
            reply = handle(message, broker_)
        if reply is not None:
            sys.stdout.write(json.dumps(reply, sort_keys=True) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
