"""The Execution Pod: where one invocation ran, and under which controls.

Start with one isolated local process. That mode enforces three things and claims
exactly those: the preflight checks in `ENVELOPE_POD_CRITERIA.md` P1, the environment
scrubbing in P2, and the limits in P3. It does not sandbox the filesystem or the
network, it does not attest anything, and the result says so in an `isolation` block
so no reader can mistake it for a container or a TEE.
"""

from __future__ import annotations

import json
import os
import resource
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from . import capsule as capsules
from . import envelope as envelopes

MODE = "local-process"
ENFORCED = [
    "capsule digest, permitted action and deadline checked before the process starts",
    "child environment scrubbed to an allowlist; secrets supplied as references only",
    "wall-clock and output limits enforced on the child",
]
NOT_ENFORCED = [
    "filesystem sandboxing: the child can read anything this user can read",
    "network egress control: the pod does not stand between the child and the network",
    "kernel isolation, containers or a TEE",
    "attestation of any kind",
]
ENV_KEEP = ("PATH", "LANG", "LC_ALL", "TZ")
# A worker that exits with this code refused. A failure may be retried; a refusal may not, because
# the retry is where a refusal quietly becomes a decision.
REFUSAL_EXIT = 3


class PodError(Exception):
    """The pod refused to start; nothing ran."""


def preflight(envelope_path, capsule_path, now: datetime | None = None):
    envelope = envelopes.load(envelope_path)
    capsule_path = Path(capsule_path)
    try:
        capsule_bytes = capsule_path.read_bytes()
    except OSError as error:
        raise PodError(f"cannot read capsule {capsule_path}: {error}") from None
    digest = envelopes.digest_bytes(capsule_bytes)
    try:
        manifest = json.loads(capsule_bytes)
    except json.JSONDecodeError as error:
        raise PodError(f"{capsule_path} is not valid JSON: {error}") from None
    problems = envelopes.validate(envelope, capsule=manifest, capsule_digest=digest)
    if envelopes.expired(envelope, now):
        problems.append(f"deadline {envelope.get('deadline')} has passed: an expired "
                        "invocation is not eligible to run")
    if not isinstance(manifest, dict) or not manifest.get("entry"):
        problems.append("the capsule declares no entry point to run")
    return envelope, manifest, digest, problems


def run(envelope_path, capsule_path, out_dir=None, worker=None, producer=None,
        now: datetime | None = None):
    envelope, manifest, digest, problems = preflight(envelope_path, capsule_path, now)
    if problems:
        raise PodError("refusing to run:\n  " + "\n  ".join(problems))
    capsule_dir = Path(capsule_path).resolve().parent
    # Absolute before the run: the child's cwd is the run directory, so a relative entry
    # would be looked up in the wrong place.
    entry = (Path(worker) if worker else capsule_dir / manifest["entry"]).resolve()
    if not entry.is_file():
        raise PodError(f"the capsule's entry point {entry} does not exist")

    out = Path(out_dir or "podrun")
    out.mkdir(parents=True, exist_ok=True)
    earlier = out / "pod-result.json"
    if earlier.is_file():
        try:
            recorded = json.loads(earlier.read_text())
        except (OSError, json.JSONDecodeError):
            recorded = {}
        if isinstance(recorded, dict) and recorded.get("verdict") == "refused":
            raise PodError(
                f"envelope {recorded.get('envelope_digest')} was refused at "
                f"{recorded.get('generated_at_utc')} ({recorded.get('reason')}); "
                f"a refusal is terminal — submit a new attempt, not this envelope again")
    budget = envelope["budget"]
    limit_seconds = float(budget["max_seconds"])
    limit_bytes = int(budget["max_output_bytes"])
    child_env = environment(envelope, manifest, digest, capsule_dir)
    log_path = out / "pod.log"

    _log(log_path, "start", envelope_digest=envelopes.envelope_digest(envelope),
         capsule_digest=digest, entry=str(entry), cwd=str(out), mode=MODE,
         env=[k for k in sorted(child_env) if k.startswith("REALM_")],
         limits={"max_seconds": limit_seconds, "max_output_bytes": limit_bytes})

    started = time.monotonic()
    rss_before = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    timed_out = False
    try:
        completed = subprocess.run([sys.executable, str(entry)],
                                   input=envelopes.canonical(envelope),
                                   cwd=str(out), env=child_env,
                                   capture_output=True, timeout=limit_seconds)
        code, body, errors = completed.returncode, completed.stdout, completed.stderr
    except subprocess.TimeoutExpired as expiry:
        timed_out = True
        code = -1
        body = expiry.stdout or b""
        errors = expiry.stderr or b""
    duration = time.monotonic() - started
    peak_rss = max(0, resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss - rss_before)

    kept_body = body[:limit_bytes]
    kept_errors = errors[:limit_bytes]
    truncated = len(body) > limit_bytes or len(errors) > limit_bytes
    (out / "stdout.bin").write_bytes(kept_body)
    (out / "stderr.bin").write_bytes(kept_errors)

    if timed_out:
        verdict = "blocked"
        reason = f"the worker exceeded {limit_seconds:g}s and was stopped"
    elif code == REFUSAL_EXIT:
        verdict = "refused"
        reason = "the worker reported a refusal"
    elif code != 0:
        verdict = "fail"
        reason = f"the worker exited {code}"
    else:
        verdict = "pass"
        reason = "the worker exited 0 within its limits"

    result = {
        "protocol": "realm-pod-result/1",
        "mode": MODE,
        "envelope_digest": envelopes.envelope_digest(envelope),
        "capsule_digest": digest,
        "producer": producer or envelope.get("producer"),
        "job": envelope.get("job"),
        "realm": envelope.get("realm"),
        "action": envelope.get("action"),
        "attempt": envelope.get("attempt"),
        "exit": code,
        "verdict": verdict,
        "reason": reason,
        "terminal": verdict == "refused",
        "evidence_digest": envelopes.digest_bytes(kept_body),
        "duration_seconds": round(duration, 4),
        "peak_rss_kb": peak_rss,
        "output": {"bytes": len(body), "kept": len(kept_body), "truncated": truncated},
        "checks": {"preflight": "passed", "limits": {"max_seconds": limit_seconds,
                                                     "max_output_bytes": limit_bytes}},
        "isolation": {"mode": MODE, "enforced": ENFORCED, "not_enforced": NOT_ENFORCED},
        # Named so a reader can tell two runs under different ceilings apart without the manifest.
        "policy": _policy_block(manifest),
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    (out / "pod-result.json").write_text(json.dumps(result, indent=2) + "\n")
    _log(log_path, "finished", verdict=verdict, exit=code, duration_seconds=round(duration, 4),
         peak_rss_kb=peak_rss, truncated=truncated, evidence_digest=result["evidence_digest"])
    return result


def _policy_block(manifest):
    model = ((manifest or {}).get("capabilities") or {}).get("model")
    if not isinstance(model, dict):
        return None
    return {"digest": capsules.policy_digest(manifest),
            "provider_class": model.get("provider_class"),
            "model": model.get("model"),
            "max_tokens": model.get("max_tokens"),
            "max_price_per_million": model.get("max_price_per_million"),
            "on_refusal": model.get("on_refusal")}


def environment(envelope, manifest, capsule_digest, capsule_dir) -> dict:
    """The child's environment: an allowlist, the invocation, and references only."""
    child = {name: os.environ[name] for name in ENV_KEEP if name in os.environ}
    child.update({
        "REALM_POD_MODE": MODE,
        "REALM_ENVELOPE_DIGEST": envelopes.envelope_digest(envelope),
        "REALM_CAPSULE_DIGEST": capsule_digest,
        "REALM_JOB": str(envelope.get("job", "")),
        "REALM_REALM": str(envelope.get("realm", "")),
        "REALM_ACTION": str(envelope.get("action", "")),
        "REALM_PROJECT": str(capsule_dir),
    })
    declared = ((manifest.get("capabilities") or {}).get("secrets") or [])
    for name in declared:
        # A reference, never a value: the pod has no secret store and does not pretend to.
        child["REALM_SECRET_REF_" + str(name).upper().replace("-", "_")] = f"ref:{name}"
    return child


def _log(path: Path, event: str, **fields) -> None:
    line = {"event": event, **fields,
            "at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    with path.open("a") as handle:
        handle.write(json.dumps(line, sort_keys=True) + "\n")
