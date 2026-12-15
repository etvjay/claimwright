#!/usr/bin/env python3
"""One paid OpenRouter test; enter a capped test key at the local prompt."""

import getpass
import json
import re
import socket
import sys
import time
import urllib.error
import urllib.request

BASE = "https://openrouter.ai/api/v1"
MODEL = "openai/gpt-4.1-nano"
PROMPT = "Reply with exactly: realm-ai-ready"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(opener, key, path, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(
        BASE + path, data=data,
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    try:
        with opener.open(req, timeout=30) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        try:
            body = json.load(error)
        except (ValueError, UnicodeError):
            body = {}
        return error.code, body


def probe(key, opener):
    status, info = request(opener, key, "/key")
    if status != 200 or not isinstance(info, dict) or not isinstance(info.get("data"), dict):
        return {"outcome": "key_check_error", "http_status": status}
    data = info["data"]
    limit, remaining = data.get("limit"), data.get("limit_remaining")
    if (data.get("is_management_key") is not False or
        type(limit) not in (int, float) or not 0 < limit <= 1 or
        type(remaining) not in (int, float) or not 0 < remaining <= 1 or
        "limit_reset" not in data or data["limit_reset"] is not None or
        data.get("include_byok_in_limit") is not True):
        return {"outcome": "key_limit_not_acceptable"}

    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": PROMPT}],
        "max_completion_tokens": 64,
        "stream": False,
        "provider": {
            "allow_fallbacks": False,
            "require_parameters": True,
            "max_price": {"prompt": 0.10, "completion": 0.40, "request": 0},
        },
    }
    start = time.monotonic()
    try:
        status, body = request(opener, key, "/chat/completions", payload)
    except (socket.timeout, TimeoutError):
        return {"outcome": "timeout", "elapsed_seconds": round(time.monotonic() - start, 3),
                "cost": "unknown; request may have been processed"}
    except (urllib.error.URLError, OSError):
        return {"outcome": "network_error", "cost": "unknown; request may have been processed"}

    result = {"provider": "OpenRouter", "requested_model": MODEL,
              "elapsed_seconds": round(time.monotonic() - start, 3), "http_status": status}
    if not isinstance(body, dict):
        return {**result, "outcome": "invalid_response"}
    if status != 200 or body.get("error"):
        error = body.get("error")
        if not isinstance(error, dict):
            error = {}
        return {**result, "outcome": "provider_error",
                "error_code": error.get("code"),
                "error_message": str(error.get("message", ""))}
    choices = body.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        return {**result, "outcome": "invalid_response"}
    choice = choices[0]
    message = choice.get("message")
    if not isinstance(message, dict):
        return {**result, "outcome": "invalid_response"}
    if not isinstance(body.get("model"), str) or not body["model"]:
        return {**result, "outcome": "invalid_response"}
    result.update({"model": body.get("model"), "usage": body.get("usage"),
                   "finish_reason": choice.get("finish_reason")})
    if choice.get("error") or choice.get("finish_reason") == "error":
        return {**result, "outcome": "provider_error", "error": choice.get("error")}
    if message.get("refusal") or choice.get("finish_reason") in ("content_filter", "refusal"):
        return {**result, "outcome": "refusal", "refusal": message.get("refusal")}
    if not isinstance(message.get("content"), str) or not message["content"]:
        return {**result, "outcome": "invalid_response"}
    return {**result, "outcome": "response", "content": message["content"]}


def main():
    if not sys.stdin.isatty():
        raise SystemExit("Run this in your own terminal; do not send a key through chat.")
    print("One paid GPT-4.1 Nano request; no retries. Enter only a $1-capped test key.")
    key = getpass.getpass("OpenRouter API key (not echoed): ").strip()
    if not re.fullmatch(r"sk-or-v1-[0-9a-f]{64}", key):
        raise SystemExit("The key does not match the documented OpenRouter API key format.")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        result = probe(key, opener)
    except (urllib.error.URLError, OSError, ValueError):
        result = {"outcome": "network_or_response_error", "cost": "unknown"}
    output = json.dumps(result, ensure_ascii=True, indent=2).replace(key, "[redacted]")
    print(output)
    return 0 if result["outcome"] == "response" else 1


if __name__ == "__main__":
    raise SystemExit(main())
