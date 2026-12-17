"""The tool broker: which tools a capsule may call, and the record when it may not.

The pod's job is to bound what a worker can reach. Until now the bound was the environment and the
limits; a worker could still import anything and open any socket, because the pod says so in its
`not_enforced` list. This module gives the worker one narrow door for anything that needs a tool, and
keeps a line for every call: allowed ones and refused ones, each with the rule that decided it.

The rule is deliberately dull. A tool is callable when its exact name appears in the capsule's
`capabilities.tools` list. There are no wildcards and no prefixes: a prefix rule is how a permission
to read a fixture becomes a permission to read whatever the next fixture is called.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

PROTOCOL = "realm-tool-policy/1"
MCP_PROTOCOL = "2024-11-05"
# The registry is the whole world a capsule can reach through the broker. A tool not here cannot be
# granted by any manifest, so the allowlist in a manifest is a subset of a fixed, reviewable set.
REGISTRY = {
    "fixture:read": {
        "description": "Read one of the capsule's own fixture files by name.",
        "input": {"name": "string"},
    },
    "text:upper": {
        "description": "Uppercase a string. Deterministic, no I/O, present so the demo has a tool "
                       "that cannot touch anything.",
        "input": {"text": "string"},
    },
}


class Denied(Exception):
    """A call outside the policy. The fields are what the pod result shows."""

    def __init__(self, tool, rule, policy_digest):
        super().__init__(f"{tool} is not permitted: {rule}")
        self.tool = tool
        self.rule = rule
        self.policy_digest = policy_digest


def _digest_json(value) -> str:
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return "sha256:" + hashlib.sha256(canonical).hexdigest()


def policy_from_manifest(manifest):
    """The policy a capsule carries, as the dict the pod writes beside the run."""
    tools = ((manifest or {}).get("capabilities") or {}).get("tools") or []
    if isinstance(tools, str):
        tools = [tools]
    policy = {"protocol": PROTOCOL, "capsule": manifest.get("capsule") if manifest else None,
              "tools": sorted({str(name) for name in tools})}
    policy["digest"] = _digest_json({"protocol": PROTOCOL, "tools": policy["tools"]})
    return policy


class Broker:
    """Every tool call goes through here, and every one leaves a line."""

    def __init__(self, policy, capsule_dir=None, log_path=None, now=None):
        self.policy = policy
        self.allowed = tuple(policy.get("tools") or ())
        self.digest = policy.get("digest")
        self.capsule_dir = Path(capsule_dir) if capsule_dir else None
        self.log_path = Path(log_path) if log_path else None
        self._now = now

    def permits(self, tool) -> bool:
        return tool in self.allowed

    def denial(self, tool) -> Denied:
        if tool not in REGISTRY:
            return Denied(tool, "no such tool exists in the broker's registry", self.digest)
        return Denied(tool, "not named in capabilities.tools", self.digest)

    def call(self, tool, arguments=None):
        """Return {"ok": True, "result": …} or {"ok": False, "denied": {…}}.

        A denial is a value, not an exception, because the caller has to be able to tell the model
        or the user what was refused and why without unwinding the run.
        """
        arguments = arguments or {}
        if not self.permits(tool):
            refused = self.denial(tool)
            self._log("denied", tool, refused.rule)
            return {"ok": False, "denied": {"tool": tool, "rule": refused.rule,
                                            "policy_digest": self.digest}}
        try:
            result = self._run(tool, arguments)
        except (KeyError, ValueError, OSError) as error:
            self._log("failed", tool, f"{type(error).__name__}: {error}")
            return {"ok": False, "error": {"tool": tool, "message": str(error)}}
        self._log("allowed", tool, None)
        return {"ok": True, "result": result}

    def _run(self, tool, arguments):
        if tool == "fixture:read":
            if self.capsule_dir is None:
                raise ValueError("this broker has no capsule directory to read fixtures from")
            name = str(arguments.get("name", ""))
            if not name or "/" in name or name.startswith("."):
                raise ValueError(f"a fixture name is a plain file name, not {name!r}")
            path = (self.capsule_dir / "fixtures" / name).resolve()
            if not path.is_file() or self.capsule_dir.resolve() not in path.parents:
                raise ValueError(f"no fixture named {name!r} in this capsule")
            return {"name": name, "text": path.read_text()[:4096]}
        if tool == "text:upper":
            return {"text": str(arguments.get("text", "")).upper()}
        raise ValueError(f"{tool} has no implementation")

    def _log(self, decision, tool, rule):
        if self.log_path is None:
            return
        at = self._now or datetime.now(timezone.utc)
        line = {"at_utc": at.strftime("%Y-%m-%dT%H:%M:%SZ"), "tool": tool,
                "decision": decision, "rule": rule, "policy_digest": self.digest}
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("a") as handle:
            handle.write(json.dumps(line, sort_keys=True) + "\n")


def load_log(path):
    """Read a tool log back, tolerating a truncated last line from a killed worker."""
    path = Path(path)
    if not path.is_file():
        return []
    lines = []
    for raw in path.read_text().splitlines():
        try:
            lines.append(json.loads(raw))
        except json.JSONDecodeError:
            continue
    return lines


def summarise(lines):
    """What the pod result shows: counts, every denial, and the policy that decided them."""
    denials = [line for line in lines if line.get("decision") == "denied"]
    return {
        "allowed": sum(1 for line in lines if line.get("decision") == "allowed"),
        "failed": sum(1 for line in lines if line.get("decision") == "failed"),
        "denied": len(denials),
        "denials": [{"tool": line.get("tool"), "rule": line.get("rule"),
                     "at_utc": line.get("at_utc")} for line in denials],
        "policy_digest": (lines[0].get("policy_digest") if lines else None),
    }
