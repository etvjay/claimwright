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
from . import tools as broker

MODE = "local-process"
CONTAINER_MODE = "container"
BROKER_ONLY_MODE = "broker-only"
MODES = (MODE, CONTAINER_MODE, BROKER_ONLY_MODE)
BROKER_IMAGE = "realm-broker:v1"
# A tag, not a digest: pinning the image by digest is what a claim of reproducibility would need,
# and this mode does not make that claim. The `not_enforced` list says so in the result.
CONTAINER_IMAGE = "python:3.12-slim"
ENFORCED = [
    "capsule digest, permitted action and deadline checked before the process starts",
    "child environment scrubbed to an allowlist; secrets supplied as references only",
    "tool calls through the broker filtered to the capsule's capabilities.tools and logged",
    "wall-clock and output limits enforced on the child",
]
NOT_ENFORCED = [
    "filesystem sandboxing: the child can read anything this user can read",
    "network egress control: the pod does not stand between the child and the network",
    "an in-process tool call that bypasses the broker: the worker can import anything",
    "kernel isolation, containers or a TEE",
    "attestation of any kind",
]
# The container mode's own lists. It enforces more than the local one and still claims nothing about
# attestation, the image digest, or the kernel it shares.
ENFORCED_CONTAINER = [
    "a read-only container root: the worker cannot write outside its output mount",
    "no network namespace at all (`--network none`)",
    "memory and pid limits on the container, plus the wall-clock and output limits",
    "only three mounts: the output directory (rw), the entry point (ro), the capsule (ro)",
    "the same environment allowlist as the local mode; secrets still references only",
    "tool calls through the broker filtered to the capsule's capabilities.tools and logged",
]
NOT_ENFORCED_CONTAINER = [
    f"image pinning by digest: the image is the tag {CONTAINER_IMAGE}, which can move",
    "a hardened seccomp or AppArmor profile: the container runs the default one",
    "kernel isolation beyond namespaces: the container shares this host's kernel",
    "attestation of any kind: nothing measures the image or the host",
    "protection from a kernel-level exploit escaping the container",
    "an in-process tool call that bypasses the broker: the worker can import anything",
]
# The broker-only mode is the container with its doors removed: the same container controls, plus a
# runner that refuses the network and process modules by name. It still claims no attestation.
ENFORCED_BROKER_ONLY = ENFORCED_CONTAINER + [
    "the entry point runs inside the broker-only runner, so `import socket`, `ssl`, `subprocess`, "
    "`ctypes` and `urllib.request` raise ImportError naming the runner",
    "`os.system`, `os.popen`, `os.fork` and the exec/spawn family raise OSError naming the runner",
    "the image contains the standard library, this repository's broker and nothing installed since",
    "the image's base is pinned by digest, not tag",
]
NOT_ENFORCED_BROKER_ONLY = [
    "a C extension that ignores sys.meta_path, or a syscall from a module already imported",
    "attestation of any kind: nothing measures the image or the host",
    "kernel isolation beyond namespaces: the container shares this host's kernel",
    "the output mount is writable by the worker, by design: it is where the result goes",
    "a hardened seccomp or AppArmor profile: the container runs the default one",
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
        now: datetime | None = None, mode: str = MODE):
    envelope, manifest, digest, problems = preflight(envelope_path, capsule_path, now)
    if problems:
        raise PodError("refusing to run:\n  " + "\n  ".join(problems))
    capsule_dir = Path(capsule_path).resolve().parent
    # Absolute before the run: the child's cwd is the run directory, so a relative entry
    # would be looked up in the wrong place.
    entry = (Path(worker) if worker else capsule_dir / manifest["entry"]).resolve()
    if not entry.is_file():
        raise PodError(f"the capsule's entry point {entry} does not exist")

    if mode not in MODES:
        raise PodError(f"unknown mode {mode!r}: the pod runs in {', '.join(MODES)}")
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
    tool_policy = broker.policy_from_manifest(manifest)
    (out / "tool-policy.json").write_text(json.dumps(tool_policy, indent=2) + "\n")
    child_env = environment(envelope, manifest, digest, capsule_dir, out=out)
    log_path = out / "pod.log"

    _log(log_path, "start", envelope_digest=envelopes.envelope_digest(envelope),
         capsule_digest=digest, entry=str(entry), cwd=str(out), mode=mode,
         env=[k for k in sorted(child_env) if k.startswith("REALM_")],
         limits={"max_seconds": limit_seconds, "max_output_bytes": limit_bytes})

    started = time.monotonic()
    rss_before = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    timed_out = False
    try:
        argv, run_cwd, run_env = _invocation(mode, entry, out, capsule_dir, child_env)
        completed = subprocess.run(argv, input=envelopes.canonical(envelope),
                                   cwd=str(run_cwd), env=run_env,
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
        "mode": mode,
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
        "isolation": {"mode": mode,
                      "enforced": _lists(mode)[0],
                      "not_enforced": _lists(mode)[1]},
        # Named so a reader can tell two runs under different ceilings apart without the manifest.
        "policy": _policy_block(manifest),
        # The broker's log, summarised: what was called, what was refused, and the policy that
        # decided it. A denial a reader cannot find is a denial that did not happen.
        "tools": broker.summarise(broker.load_log(out / "tools.jsonl")),
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    (out / "pod-result.json").write_text(json.dumps(result, indent=2) + "\n")
    _log(log_path, "finished", verdict=verdict, exit=code, duration_seconds=round(duration, 4),
         peak_rss_kb=peak_rss, truncated=truncated, evidence_digest=result["evidence_digest"])
    return result


def _lists(mode):
    return {MODE: (ENFORCED, NOT_ENFORCED),
            CONTAINER_MODE: (ENFORCED_CONTAINER, NOT_ENFORCED_CONTAINER),
            BROKER_ONLY_MODE: (ENFORCED_BROKER_ONLY, NOT_ENFORCED_BROKER_ONLY)}[mode]


def ensure_broker_image():
    """Build the broker-only image if this host does not have it yet.

    The build is the one place this mode touches the network, and it happens once per host. The
    Dockerfile pins its base by digest, so a rebuild cannot quietly pick up a different interpreter.
    """
    probe = subprocess.run(["docker", "image", "inspect", BROKER_IMAGE],
                           capture_output=True, text=True)
    if probe.returncode == 0:
        return BROKER_IMAGE
    root = Path(__file__).resolve().parents[1]
    built = subprocess.run(["docker", "build", "-q", "-f", str(root / "docker" / "broker.Dockerfile"),
                            "-t", BROKER_IMAGE, str(root)],
                           capture_output=True, text=True)
    if built.returncode != 0:
        raise PodError(f"the broker-only image {BROKER_IMAGE} is missing and would not build:\n"
                       f"  {built.stderr.strip()[-800:]}")
    return BROKER_IMAGE


def _invocation(mode, entry, out, capsule_dir, child_env):
    """The argv, working directory and environment for whichever mode was asked for."""
    if mode == MODE:
        return [sys.executable, str(entry)], out, child_env
    mounts = ["-v", f"{Path(out).resolve()}:/work",
              "-v", f"{Path(entry).resolve()}:/entry.py:ro",
              "-v", f"{Path(capsule_dir).resolve()}:/capsule:ro"]
    argv = ["docker", "run", "--rm", "-i", "--network", "none", "--read-only",
            "--tmpfs", "/tmp", "--memory", "256m", "--pids-limit", "64",
            *mounts, "-w", "/work"]
    for name, value in sorted(child_env.items()):
        if name.startswith("REALM_"):
            argv += ["-e", f"{name}={value}"]
    # The paths the child sees are the mount points, not the host's.
    for name in ("REALM_PROJECT", "REALM_TOOL_POLICY", "REALM_TOOL_LOG"):
        if name in child_env:
            argv += ["-e", f"{name}={_in_container(name, child_env[name], out, capsule_dir)}"]
    if mode == BROKER_ONLY_MODE:
        ensure_broker_image()
        # The worker runs as `nobody`; the output mount is the one place it may write, so it is the
        # one place this mode opens up.
        Path(out).chmod(0o777)
        argv += [BROKER_IMAGE, "/entry.py"]
    else:
        argv += [CONTAINER_IMAGE, "python", "/entry.py"]
    return argv, out, {"PATH": child_env.get("PATH", "/usr/local/bin:/usr/bin:/bin")}


def _in_container(name, value, out, capsule_dir):
    path = Path(value).resolve()
    for host, mounted in ((Path(capsule_dir).resolve(), "/capsule"),
                          (Path(out).resolve(), "/work")):
        try:
            return mounted + "/" + str(path.relative_to(host))
        except ValueError:
            continue
    return value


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


def environment(envelope, manifest, capsule_digest, capsule_dir, out=None) -> dict:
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
    if out is not None:
        child.update({
            "REALM_TOOL_POLICY": str(Path(out).resolve() / "tool-policy.json"),
            "REALM_TOOL_LOG": str(Path(out).resolve() / "tools.jsonl"),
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
