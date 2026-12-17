"""A worker that talks to its own tool server, and reports what the server refused.

This is the scoped MCP demo of M8: one permitted call succeeds, one out-of-scope call is denied, and
the denial comes back as a value the worker can print rather than as a crash it has to interpret. The
denial also lands in the tool log the pod reads, so the same fact appears in `pod-result.json`.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SERVER = HERE.parent.parent / "mcp_server.py"


def ask(process, message):
    process.stdin.write(json.dumps(message) + "\n")
    process.stdin.flush()
    return json.loads(process.stdout.readline())


def main():
    process = subprocess.Popen([sys.executable, str(SERVER)], stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, text=True, cwd=str(HERE),
                               env=dict(os.environ))
    transcript = []
    try:
        transcript.append(ask(process, {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                                        "params": {}}))
        transcript.append(ask(process, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}))
        transcript.append(ask(process, {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                                        "params": {"name": "text:upper",
                                                   "arguments": {"text": "hello"}}}))
        transcript.append(ask(process, {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                                        "params": {"name": "fixture:read",
                                                   "arguments": {"name": "accept.json"}}}))
    finally:
        process.stdin.close()
        process.wait(timeout=10)

    permitted = transcript[2].get("result", {})
    denied = transcript[3].get("error", {})
    summary = {
        "tools_listed": [tool["name"] for tool in transcript[1]["result"]["tools"]],
        "permitted": "HELLO" in json.dumps(permitted),
        "denied": {"tool": (denied.get("data") or {}).get("tool"),
                   "rule": (denied.get("data") or {}).get("rule"),
                   "code": denied.get("code")},
    }
    (Path.cwd() / "mcp-demo.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    return 0 if summary["permitted"] and summary["denied"]["tool"] == "fixture:read" else 1


if __name__ == "__main__":
    raise SystemExit(main())
