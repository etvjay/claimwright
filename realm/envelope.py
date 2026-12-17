"""The Job Envelope: what one run was asked and authorized to do.

A capsule says what may run. An envelope says what *this* invocation was asked to do,
by whom, under which grant, until when, and on which attempt. It is canonical so that
its digest is a stable name: the same invocation described twice is the same bytes.

It carries no authority of its own. A valid envelope does not prove the input is good,
the grant is active, or the result is correct; it records what was asked and lets a
result bind back to that record.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

PROTOCOL = "realm-envelope/1"
DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")

REQUIRED = ("protocol", "chain", "realm", "job", "capsule", "input", "requester",
            "action", "grant", "deadline", "attempt", "budget")

# A name a person would use for a key, and a shape a key has. The envelope is a public
# description of an invocation, so neither belongs in it.
SECRET_NAMES = {"privatekey", "private_key", "secret", "secrets", "password", "passphrase",
                "mnemonic", "seed", "apikey", "api_key", "token", "bearer", "credential"}
SECRET_SHAPES = ("-----BEGIN", "-----BEGIN PRIVATE KEY-----", "PRIVATE KEY-----")


class EnvelopeError(Exception):
    """The envelope is malformed, inconsistent, or carries something it must not."""


def digest_bytes(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def file_digest(path) -> str:
    return digest_bytes(Path(path).read_bytes())


def canonical(envelope: dict) -> bytes:
    return (json.dumps(envelope, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True) + "\n").encode()


def envelope_digest(envelope: dict) -> str:
    return digest_bytes(canonical(envelope))


def new(*, chain: str, realm: str, job: str, capsule_digest: str, input_digest: str,
        requester: str, action: str, grant: str, deadline: str, attempt: int = 1,
        budget_seconds: float = 60.0, budget_bytes: int = 65536,
        producer: str | None = None, capsule: dict | None = None,
        capsule_digest_for_check: str | None = None) -> dict:
    envelope = {
        "protocol": PROTOCOL,
        "chain": chain,
        "realm": realm,
        "job": str(job),
        "capsule": {"digest": capsule_digest},
        "input": {"digest": input_digest},
        "requester": requester,
        "action": action,
        "grant": grant,
        "deadline": deadline,
        "attempt": int(attempt),
        "budget": {"max_seconds": float(budget_seconds), "max_output_bytes": int(budget_bytes)},
    }
    if producer:
        envelope["producer"] = producer
    problems = validate(envelope, capsule=capsule,
                        capsule_digest=capsule_digest_for_check)
    if problems:
        raise EnvelopeError("refusing to write an envelope that is not valid:\n  "
                            + "\n  ".join(problems))
    return envelope


def load(path) -> dict:
    path = Path(path)
    try:
        envelope = json.loads(path.read_text())
    except OSError as error:
        raise EnvelopeError(f"cannot read {path}: {error}") from None
    except json.JSONDecodeError as error:
        raise EnvelopeError(f"{path} is not valid JSON: {error}") from None
    if not isinstance(envelope, dict):
        raise EnvelopeError(f"{path} must hold a JSON object")
    return envelope


def validate(envelope: dict, capsule: dict | None = None,
             capsule_digest: str | None = None) -> list[str]:
    """Every problem, named by field. An empty list means the envelope is well formed."""
    if not isinstance(envelope, dict):
        return ["the envelope must be a JSON object"]
    problems: list[str] = []
    for field in REQUIRED:
        if field not in envelope:
            problems.append(f"missing required field: {field}")
    if envelope.get("protocol") != PROTOCOL:
        problems.append(f"protocol must be {PROTOCOL!r}, not {envelope.get('protocol')!r}")
    for field in ("chain", "realm", "job", "requester", "action", "grant"):
        if field in envelope and (not isinstance(envelope[field], str) or not envelope[field].strip()):
            problems.append(f"{field} must be a non-empty string")
    for field in ("capsule", "input"):
        block = envelope.get(field)
        if not isinstance(block, dict):
            problems.append(f"{field} must be an object carrying a digest")
            continue
        digest = block.get("digest")
        if not isinstance(digest, str) or not DIGEST.match(digest):
            problems.append(f"{field}.digest must be sha256:<64 hex>")
    deadline = envelope.get("deadline")
    if isinstance(deadline, str):
        if _parse_time(deadline) is None:
            problems.append(f"deadline must be an RFC 3339 timestamp, not {deadline!r}")
    elif "deadline" in envelope:
        problems.append("deadline must be a string timestamp")
    attempt = envelope.get("attempt")
    if not isinstance(attempt, int) or isinstance(attempt, bool) or attempt < 1:
        problems.append(f"attempt must be a positive integer, not {attempt!r}")
    budget = envelope.get("budget")
    if not isinstance(budget, dict):
        problems.append("budget must be an object")
    else:
        seconds = budget.get("max_seconds")
        if not isinstance(seconds, (int, float)) or isinstance(seconds, bool) or seconds <= 0:
            problems.append(f"budget.max_seconds must be positive, not {seconds!r}")
        size = budget.get("max_output_bytes")
        if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
            problems.append(f"budget.max_output_bytes must be a positive integer, not {size!r}")

    problems += _secret_problems(envelope)

    if capsule is not None:
        if not isinstance(capsule.get("capabilities"), dict):
            problems.append("the capsule carries no capabilities block to check the action against")
        else:
            permitted = (capsule.get("capabilities", {}).get("chain") or {}).get("transaction") or []
            action = envelope.get("action")
            if isinstance(action, str) and action not in permitted:
                problems.append(f"action {action!r} is not permitted by the capsule "
                                f"(it permits {sorted(permitted) or 'nothing'})")
        if capsule_digest is not None:
            recorded = (envelope.get("capsule") or {}).get("digest")
            if recorded != capsule_digest:
                problems.append(f"capsule.digest does not match the manifest: envelope says "
                                f"{recorded}, the file is {capsule_digest}")
    return problems


def expired(envelope: dict, now: datetime | None = None) -> bool:
    when = _parse_time(envelope.get("deadline") or "")
    if when is None:
        return False
    now = now or datetime.now(timezone.utc)
    return when <= now


def bind(envelope_path, result_path, producer: str, evidence_path=None,
         capsule_path=None) -> dict:
    envelope_path, result_path = Path(envelope_path), Path(result_path)
    envelope = load(envelope_path)
    problems = validate(envelope)
    if problems:
        raise EnvelopeError("refusing to bind an invalid envelope:\n  " + "\n  ".join(problems))
    if not producer or not producer.strip():
        raise EnvelopeError("a binding needs a producer: the invocation records who asked, "
                           "the binding records who answered")
    binding = {
        "protocol": "realm-binding/1",
        "envelope_digest": envelope_digest(envelope),
        "result_digest": file_digest(result_path),
        "input_digest": (envelope.get("input") or {}).get("digest"),
        "producer": producer,
        "job": envelope.get("job"),
        "action": envelope.get("action"),
    }
    if capsule_path is not None:
        binding["policy_digest"] = _policy_from_capsule(envelope, capsule_path)
        if binding["policy_digest"] is not None:
            # A model answered. An answer that cannot name what it read is a claim, and a claim
            # with a policy attached looks more authoritative than it is.
            citations = _citations(result_path)
            if not citations:
                raise EnvelopeError(
                    f"an AI result must name its citations: {result_path} has no non-empty "
                    f"\"citations\" list, and this capsule's policy asks for a model")
            binding["citations"] = citations
            binding["citations_digest"] = _digest_json(citations)
    if evidence_path is not None:
        binding["evidence_digest"] = file_digest(evidence_path)
    return binding


def _citations(result_path):
    """The citations a result names, or an empty list when it names none."""
    try:
        data = json.loads(Path(result_path).read_text())
    except (OSError, json.JSONDecodeError):
        return []
    citations = data.get("citations") if isinstance(data, dict) else None
    if not isinstance(citations, list):
        return []
    return [str(item) for item in citations if str(item).strip()]


def _digest_json(value):
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return "sha256:" + hashlib.sha256(canonical).hexdigest()


def _policy_from_capsule(envelope, capsule_path):
    """The model policy of the capsule this envelope names, or a refusal.

    The capsule is an argument rather than a lookup because a binding made against the wrong
    manifest would name limits nobody agreed to, which is worse than no binding at all.
    """
    from . import capsule as capsules
    path = Path(capsule_path)
    raw = path.read_bytes()
    named = (envelope.get("capsule") or {}).get("digest")
    actual = digest_bytes(raw)
    if named and named != actual:
        raise EnvelopeError(f"the capsule at {path} is not the one this envelope names "
                            f"({actual}, envelope names {named})")
    return capsules.policy_digest(json.loads(raw))


def validate_binding(envelope_path, binding_path, result_path=None,
                     capsule_path=None) -> list[str]:
    envelope = load(envelope_path)
    try:
        binding = json.loads(Path(binding_path).read_text())
    except (OSError, json.JSONDecodeError) as error:
        return [f"cannot read binding {binding_path}: {error}"]
    if not isinstance(binding, dict):
        return ["the binding must be a JSON object"]
    problems: list[str] = []
    current = envelope_digest(envelope)
    if binding.get("envelope_digest") != current:
        problems.append(f"binding names envelope {binding.get('envelope_digest')}, "
                        f"the file is {current}")
    if not isinstance(binding.get("producer"), str) or not binding.get("producer", "").strip():
        problems.append("binding has no producer")
    if not binding.get("input_digest"):
        problems.append("binding names no input digest: a result that cannot name its input "
                        "cannot be checked against it")
    if result_path is not None:
        actual = file_digest(result_path)
        if binding.get("result_digest") != actual:
            problems.append(f"binding names result {binding.get('result_digest')}, "
                            f"the file is {actual}")
    if capsule_path is not None and "policy_digest" in binding:
        expected = _policy_from_capsule(envelope, capsule_path)
        if binding.get("policy_digest") != expected:
            problems.append(f"binding names policy {binding.get('policy_digest')}, "
                            f"the capsule's policy is {expected}")
        elif expected is not None:
            citations = binding.get("citations")
            if not citations:
                problems.append("binding names no citations: an AI result that cannot say what "
                                "it read cannot be checked")
            elif binding.get("citations_digest") != _digest_json(citations):
                problems.append(f"binding names citations digest "
                                f"{binding.get('citations_digest')}, the citations in the binding "
                                f"hash to {_digest_json(citations)}")
    return problems


def _secret_problems(node, path: str = "") -> list[str]:
    problems = []
    if isinstance(node, dict):
        for key, value in node.items():
            where = f"{path}.{key}" if path else key
            if isinstance(key, str) and key.strip().lower().replace("-", "_") in SECRET_NAMES:
                problems.append(f"{where}: the envelope describes an invocation, it does not "
                                "carry secrets or key material")
            problems += _secret_problems(value, where)
    elif isinstance(node, list):
        for index, item in enumerate(node):
            problems += _secret_problems(item, f"{path}[{index}]")
    elif isinstance(node, str):
        for shape in SECRET_SHAPES:
            if shape in node:
                problems.append(f"{path}: the envelope carries what looks like private key material")
                break
    return problems


def _parse_time(text: str) -> datetime | None:
    if not isinstance(text, str) or not text.strip():
        return None
    candidate = text.strip().replace("Z", "+00:00")
    try:
        when = datetime.fromisoformat(candidate)
    except ValueError:
        return None
    if when.tzinfo is None:
        return None
    return when.astimezone(timezone.utc)
