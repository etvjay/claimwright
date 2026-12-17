"""Agent Capsule manifests: what a capsule may ask for, and what it may never.

A capsule is a manifest, not a grant. Validating one says the manifest is
well-formed and asks for nothing outside the allowlist; it does not authorize
anything, install anything, or move value.
"""

import hashlib
import json
import re

SCHEMA = 1
REQUIRED = ("capsule", "purpose", "entry", "runtime", "capabilities", "schemas",
            "fixtures", "evaluation")
RUNTIME_REQUIRED = ("release", "source_commit")
CAPABILITIES = ("chain", "network", "model", "filesystem", "secrets", "tools")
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
# A capsule that asks for a model asks for a policy, not a capability. The four numbers and the
# refusal behaviour are the whole difference between "this may call a model" and "this may spend
# what it likes on whatever it likes".
MODEL_PROVIDER_CLASSES = ("openrouter", "local", "fixture")
MODEL_FIELDS = ("provider_class", "model", "max_tokens", "max_price_per_million", "on_refusal")
MODEL_NAME = re.compile(r"^[a-z0-9-]+/[A-Za-z0-9._-]+$")
MAX_TOKENS_CEILING = 20000
ON_REFUSAL = ("record", "stop")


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


def policy_digest(manifest) -> str | None:
    """A digest of the model policy, or None when the capsule asks for no model.

    A result can then name the limits it was produced inside, and a reader can tell two runs
    under different ceilings apart without holding either manifest.
    """
    model = ((manifest or {}).get("capabilities") or {}).get("model")
    if not model:
        return None
    canonical = json.dumps(model, sort_keys=True, separators=(",", ":")).encode()
    return "sha256:" + hashlib.sha256(canonical).hexdigest()


def _tool_grants(tools):
    """Check the tool grants: names from the broker's registry, and nothing wider than a name."""
    if tools is None:
        return []
    from . import tools as broker
    if not isinstance(tools, list):
        return ["capabilities.tools must be a list of tool names, not a single name or a pattern"]
    problems = []
    for name in tools:
        if not isinstance(name, str):
            problems.append(f"capabilities.tools names a non-string tool: {name!r}")
        elif any(mark in name for mark in ("*", "?", ":")) and name not in broker.REGISTRY:
            problems.append(f"capabilities.tools names {name!r}, which is not a tool in the "
                            f"broker's registry: grants are exact names, never patterns")
        elif name not in broker.REGISTRY:
            problems.append(f"capabilities.tools names {name!r}, which is not a tool in the "
                            f"broker's registry")
    return problems


def _model_policy(model):
    """Check a capsule's model policy, or refuse the bare capability.

    `"model": false` means no model and needs no policy. `"model": true` is refused because it
    asks for a capability with no limit: the fields below are what make a violation detectable at
    validate time rather than at the first expensive request.
    """
    if not model:
        return []
    if not isinstance(model, dict):
        return ["capabilities.model must be a policy object when a capsule asks for a model"]
    problems = []
    for field in MODEL_FIELDS:
        if field not in model:
            problems.append(f"missing capabilities.model.{field}")
    provider = model.get("provider_class")
    if provider is not None and provider not in MODEL_PROVIDER_CLASSES:
        problems.append(f"capabilities.model.provider_class is not one of "
                        f"{', '.join(MODEL_PROVIDER_CLASSES)}: {provider!r}")
    name = model.get("model")
    if name is not None and not MODEL_NAME.match(str(name)):
        problems.append(f"capabilities.model.model is not a provider/model name: {name!r}")
    tokens = model.get("max_tokens")
    if tokens is not None:
        if not isinstance(tokens, int) or isinstance(tokens, bool) or tokens < 1 \
                or tokens > MAX_TOKENS_CEILING:
            problems.append(f"capabilities.model.max_tokens must be a whole number between 1 and "
                            f"{MAX_TOKENS_CEILING}: {tokens!r}")
    price = model.get("max_price_per_million")
    if price is not None:
        if not isinstance(price, (int, float)) or isinstance(price, bool) or price <= 0:
            problems.append(f"capabilities.model.max_price_per_million must be positive: {price!r}")
    behaviour = model.get("on_refusal")
    if behaviour is not None and behaviour not in ON_REFUSAL:
        problems.append(f"capabilities.model.on_refusal must be one of "
                        f"{', '.join(ON_REFUSAL)}: {behaviour!r}")
    return problems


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
    if isinstance(capabilities, dict):
        problems.extend(_model_policy(capabilities.get("model")))
        problems.extend(_tool_grants(capabilities.get("tools")))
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
