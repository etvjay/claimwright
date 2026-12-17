#!/usr/bin/env python3
"""Experimental local relay, with no authentication or provenance guarantees."""

import json
import os
import pathlib
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

from openrouter_probe import MODEL, NoRedirect, request

ROOT = pathlib.Path(__file__).resolve().parent
import setup  # noqa: E402  (same directory)

KEY = str(setup.TOOLS / "gnokey_linux_amd64")
PACKAGE = "gno.land/r/realm-ai-lab/livegateway"
REMOTE = "127.0.0.1:36657"


class RelayError(Exception):
    pass


def query(home):
    command = [KEY, "query", "-home", home, "-remote", REMOTE,
               "-data", PACKAGE + ":", "vm/qrender"]
    output = subprocess.run(command, capture_output=True, text=True,
                            check=True, timeout=30).stdout
    if "data: " not in output:
        raise RelayError("missing realm data")
    state = {}
    for line in output.split("data: ", 1)[1].splitlines():
        name, separator, value = line.partition("=")
        if not separator or name in state:
            raise RelayError("invalid realm data")
        state[name] = value
    if set(state) != {"id", "state", "prompt", "model", "result_hex", "accepted"}:
        raise RelayError("invalid realm fields")
    return state


def fulfill(home, request_id, model, answer_hex):
    command = [KEY, "maketx", "call", "-home", home, "-insecure-password-stdin",
               "-pkgpath", PACKAGE, "-func", "Fulfill", "-args", request_id,
               "-args", model, "-args", answer_hex, "-gas-fee", "2000000ugnot",
               "-gas-wanted", "20000000", "-simulate", "skip", "-broadcast",
               "-chainid", "realm-ai-local", "-remote", REMOTE, "devtest"]
    response = subprocess.run(command, input="realm-lab-test-only\n", text=True,
                              capture_output=True, timeout=60)
    output = response.stdout + response.stderr
    if response.returncode or not re.search(r"HEIGHT:\s+[1-9]\d*", output):
        raise RelayError("fulfillment transaction failed")
    height = re.search(r"HEIGHT:\s+(\d+)", output).group(1)
    tx = re.search(r"TX HASH:\s+(\S+)", output)
    return {"height": int(height), "tx_hash": tx.group(1) if tx else None}


def provider_result(prompt, key):
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_completion_tokens": 64,
        "stream": False,
        "provider": {"allow_fallbacks": False, "require_parameters": True,
                     "max_price": {"prompt": 0.10, "completion": 0.40, "request": 0}},
    }
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    start = time.monotonic()
    try:
        status, body = request(opener, key, "/chat/completions", payload)
    except (socket.timeout, TimeoutError):
        return {"outcome": "timeout", "cost": "unknown; request may have been processed"}
    except (urllib.error.URLError, OSError, ValueError):
        return {"outcome": "network_or_response_error",
                "cost": "unknown; request may have been processed"}
    details = {"http_status": status, "elapsed_seconds": round(time.monotonic() - start, 3)}
    if not isinstance(body, dict):
        return {**details, "outcome": "invalid_response"}
    if status != 200 or body.get("error"):
        error = body.get("error") if isinstance(body.get("error"), dict) else {}
        code = error.get("code")
        return {**details, "outcome": "provider_error",
                "error_code": code if type(code) is int else None}
    choices = body.get("choices")
    choice = choices[0] if isinstance(choices, list) and choices and isinstance(choices[0], dict) else {}
    message = choice.get("message") if isinstance(choice.get("message"), dict) else {}
    if choice.get("error") or choice.get("finish_reason") == "error":
        return {**details, "outcome": "provider_error"}
    if message.get("refusal") or choice.get("finish_reason") in ("refusal", "content_filter"):
        return {**details, "outcome": "refusal"}
    content, model = message.get("content"), body.get("model")
    if (choice.get("finish_reason") != "stop" or model != MODEL or
        not isinstance(content, str) or not content or key in content or
        "sk-or-v1-" in content or len(content.encode()) > 512):
        return {**details, "outcome": "invalid_response"}
    usage = body.get("usage")
    if isinstance(usage, dict):
        usage = {k: usage[k] for k in ("prompt_tokens", "completion_tokens",
                                       "total_tokens", "cost")
                 if type(usage.get(k)) in (int, float)}
    else:
        usage = None
    upstream = body.get("provider")
    if (not isinstance(upstream, str) or not re.fullmatch(r"[A-Za-z0-9 ._-]{1,100}", upstream)
        or key in upstream or "sk-or-v1-" in upstream):
        upstream = None
    return {**details, "outcome": "response", "model": model, "content": content,
            "upstream_provider": upstream, "usage": usage}


def relay(state, infer, submit):
    if state.get("state") != "pending" or not re.fullmatch(r"[1-9]\d*", state.get("id", "")):
        raise RelayError("no pending request")
    if not state.get("prompt"):
        raise RelayError("empty prompt")
    response = infer(state["prompt"])
    if response.get("outcome") != "response":
        return response
    content = response.get("content")
    if (not isinstance(content, str) or not content or len(content.encode()) > 512 or
        response.get("model") != MODEL):
        return {"outcome": "invalid_response"}
    transaction = submit(state["id"], response["model"], content.encode().hex())
    return {**response, "request_id": state["id"], "transaction": transaction}


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("--fixture", "--live"):
        raise SystemExit("Specify --fixture or --live.")
    home = os.environ.get("REALM_LAB_TEST_HOME")
    if not home:
        raise SystemExit("Missing isolated local test keybase.")
    state = query(home)
    if sys.argv[1] == "--fixture":
        infer = lambda prompt: {"outcome": "response", "model": MODEL,
                                "content": "fixture response", "source": "fixture"}
    else:
        raw = pathlib.Path("/root/apart/.env").read_text()
        keys = re.findall(r"(?<![A-Za-z0-9])sk-or-v1-[0-9a-f]{64}(?![A-Za-z0-9])", raw)
        if len(keys) != 1:
            raise SystemExit("Cannot identify exactly one OpenRouter key.")
        key = keys[0]
        infer = lambda prompt: provider_result(prompt, key)
    result = relay(state, infer, lambda request_id, model, answer: fulfill(home, request_id, model, answer))
    print(json.dumps(result, ensure_ascii=True))
    return 0 if result["outcome"] == "response" else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RelayError, OSError, subprocess.SubprocessError) as exc:
        print(json.dumps({"outcome": "relay_error", "message": str(exc)}))
        raise SystemExit(1)
