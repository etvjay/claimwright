"""Agent Capsule manifests: what a capsule may ask for, and what it may never.

A capsule is a manifest, not a grant. Validating one says the manifest is
well-formed and asks for nothing outside the allowlist; it does not authorize
anything, install anything, or move value.
"""

import json
import re

SCHEMA = 1
REQUIRED = ("capsule", "purpose", "entry", "runtime", "capabilities", "schemas",
            "fixtures", "evaluation")
RUNTIME_REQUIRED = ("release", "source_commit")
CAPABILITIES = ("chain", "network", "model", "filesystem", "secrets")
# Authority over value is not a capability a capsule may hold by default: the realm's
# deterministic rule settles, and a named person approves. A manifest that asks for it
# is refused before anything runs.
# A tuple, not a set: the problems come out in this order every time, so the same
# manifest prints the same report.
FORBIDDEN = (
    ("capabilities.chain.transaction_authority", "a capsule may not hold transaction authority"),
    ("capabilities.custody", "a capsule may not hold custody of assets"),
    ("runtime.allow_unpinned", "a capsule may not run an unpinned runtime"),
)
# A pin is a release tag and a 40-hex commit, or it is a branch name that moves.
RELEASE_PIN = re.compile(r"^v\d+\.\d+\.\d+$")
COMMIT_PIN = re.compile(r"^[0-9a-f]{40}$")
# Names that are refused by the rule below rather than by the allowlist, so the
# report names the real problem once instead of twice.
FORBIDDEN_CAPABILITIES = ("custody",)
SECRET_KEYS = re.compile(r"(secret|mnemonic|seed|password|private_key|api_key)", re.I)


class CapsuleError(Exception):
    pass


def load(path):
    with open(path) as handle:
        return json.load(handle)


def _walk(value, prefix=""):
    if isinstance(value, dict):
        for key, item in value.items():
            joined = f"{prefix}.{key}" if prefix else key
            yield joined, item
            yield from _walk(item, joined)


def validate(manifest):
    """Return the list of problems. An empty list means the manifest may run."""
    problems = []
    if not isinstance(manifest, dict):
        return ["the manifest is not a JSON object"]
    for field in REQUIRED:
        if field not in manifest:
            problems.append(f"missing required field: {field}")
    if manifest.get("capsule") != SCHEMA:
        problems.append(f"capsule must be {SCHEMA}, got {manifest.get('capsule')!r}")
    runtime = manifest.get("runtime")
    if isinstance(runtime, dict):
        for field in RUNTIME_REQUIRED:
            if not runtime.get(field):
                problems.append(f"missing runtime.{field}")
        if runtime.get("release") and not RELEASE_PIN.match(str(runtime["release"])):
            problems.append(f"runtime.release is not a release tag: {runtime['release']!r}")
        if runtime.get("source_commit") and not COMMIT_PIN.match(str(runtime["source_commit"])):
            problems.append(f"runtime.source_commit is not a full commit hash: "
                            f"{runtime['source_commit']!r}")
    elif "runtime" in manifest:
        problems.append("runtime must be an object")
    capabilities = manifest.get("capabilities")
    if isinstance(capabilities, dict):
        for name in capabilities:
            if name not in CAPABILITIES and name not in FORBIDDEN_CAPABILITIES:
                problems.append(f"capabilities.{name} is not an allowed capability")
    elif "capabilities" in manifest:
        problems.append("capabilities must be an object")
    fields = dict(_walk(manifest))
    for path, why in FORBIDDEN:
        if fields.get(path):
            problems.append(f"{why} ({path}={fields[path]!r})")
    for path, value in fields.items():
        if SECRET_KEYS.search(path) and isinstance(value, str) and value.strip():
            problems.append(f"{path} carries a secret in plaintext; pass it at run time instead")
    fixtures = manifest.get("fixtures")
    if isinstance(fixtures, dict):
        for name in ("accept", "reject"):
            if not fixtures.get(name):
                problems.append(f"fixtures.{name} is required: a capsule ships one of each")
    elif "fixtures" in manifest:
        problems.append("fixtures must be an object with accept and reject")
    return problems
