#!/usr/bin/env python3
"""Local evidence experiment. Neither source nor worker authenticity is proven."""

import datetime
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import time
import urllib.request
from decimal import Decimal, InvalidOperation

import live_worker
from openrouter_probe import MODEL, NoRedirect

ROOT = pathlib.Path(__file__).resolve().parent
EVIDENCE = ROOT / "evidence"
SOURCE = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_day.geojson"
SOURCE_M25 = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson"
CLAUSE = "Review if the USGS worldwide past-day feed contains an earthquake of magnitude 5.5 or greater."
CLAUSE_M25 = "Review if the USGS worldwide past-day M2.5+ feed contains an earthquake of magnitude 5.5 or greater."
# The worker refuses a source the realm could not have created; keep in step
# with resolveSource in evidence_gateway/evidence.gno.
ALLOWED = {SOURCE: CLAUSE, SOURCE_M25: CLAUSE_M25}
PACKAGE = "gno.land/r/realm-ai-lab/evidence"
MAX_AGE_MS = 15 * 60 * 1000


class EvidenceError(Exception):
    pass


def digest(data):
    return hashlib.sha256(data).hexdigest()


def validate_source(raw, source, now_ms):
    if source not in ALLOWED:
        raise EvidenceError("source not allowed")
    try:
        data = json.loads(raw, parse_float=Decimal)
        metadata, features = data["metadata"], data["features"]
        generated = metadata["generated"]
        count = metadata["count"]
        if (data["type"] != "FeatureCollection" or metadata["url"] != source or
            metadata["status"] != 200 or type(generated) is not int or
            type(count) is not int or not isinstance(features, list) or
            count != len(features) or len(str(generated)) != 13):
            raise EvidenceError("invalid source metadata")
        if generated < now_ms - MAX_AGE_MS or generated > now_ms + 60_000:
            raise EvidenceError("source generation time is stale or in the future")
        magnitudes = []
        for feature in features:
            props = feature["properties"]
            magnitude, event_time = props["mag"], props["time"]
            if type(magnitude) not in (int, Decimal) or type(event_time) is not int:
                raise EvidenceError("missing or invalid event data")
            magnitude = Decimal(magnitude)
            if (not magnitude.is_finite() or not Decimal("-5") <= magnitude <= Decimal("10") or
                event_time < generated - 86_400_000 or event_time > generated + 60_000):
                raise EvidenceError("invalid event magnitude or time")
            magnitudes.append(magnitude)
    except EvidenceError:
        raise
    except (ValueError, TypeError, KeyError, InvalidOperation, UnicodeError) as exc:
        raise EvidenceError("invalid source data") from exc
    qualified = sum(1 for magnitude in magnitudes if magnitude >= Decimal("5.5"))
    return {"generated_ms": generated, "event_count": count,
            "qualifying_count": qualified,
            "maximum_magnitude": str(max(magnitudes)) if magnitudes else None,
            "decision": "review" if qualified else "no_review"}


def make_prompt(clause, source, facts):
    stamp = datetime.datetime.fromtimestamp(
        facts["generated_ms"] / 1000, datetime.timezone.utc
    ).isoformat()
    return (
        "Evaluate this hypothetical clause using only the stated facts. "
        "Return a JSON object with exactly two keys: decision and reason. "
        "decision must be review or no_review; reason must briefly mention USGS. "
        "Do not recommend payment or claim independent source verification.\n"
        f"Clause: {clause}\nSource: {source}\n"
        f"Source generation time UTC: {stamp}\n"
        f"Events in feed: {facts['event_count']}; magnitude 5.5 or greater: "
        f"{facts['qualifying_count']}; maximum magnitude: {facts['maximum_magnitude']}."
    )


def validate_answer(response):
    if response.get("outcome") != "response":
        return response
    try:
        if (response.get("model") != MODEL or not isinstance(response.get("content"), str)
            or len(response["content"].encode()) > 512):
            raise EvidenceError("invalid model")
        value = json.loads(response["content"])
        if (not isinstance(value, dict) or set(value) != {"decision", "reason"} or
            value["decision"] not in ("review", "no_review") or
            not isinstance(value["reason"], str) or not 1 <= len(value["reason"]) <= 300 or
            "usgs" not in value["reason"].lower()):
            raise EvidenceError("invalid model answer")
    except (ValueError, KeyError, TypeError, EvidenceError):
        return {"outcome": "invalid_model_answer"}
    return {**response, "decision": value["decision"]}


def snapshot_path(source_digest):
    if not re.fullmatch(r"[0-9a-f]{64}", source_digest):
        raise EvidenceError("invalid snapshot digest")
    return EVIDENCE / ("usgs-" + source_digest + ".json")


def retain(path, content):
    EVIDENCE.mkdir(mode=0o700, exist_ok=True)
    try:
        with path.open("xb") as file:
            file.write(content)
    except FileExistsError:
        if path.read_bytes() != content:
            raise EvidenceError("existing evidence differs")


def prepare(source, raw, now_ms):
    if source not in ALLOWED:
        raise EvidenceError("source not allowed")
    facts = validate_source(raw, source, now_ms)
    prompt = make_prompt(ALLOWED[source], source, facts)
    source_digest = digest(raw)
    prompt_digest = digest(prompt.encode())
    retain(snapshot_path(source_digest), raw)
    retain(EVIDENCE / ("prompt-" + prompt_digest + ".txt"), prompt.encode())
    return {"source": source, "source_sha256": source_digest, "facts": facts,
            "prompt_sha256": prompt_digest, "prompt": prompt}


def fetch_source(url=SOURCE):
    if url not in ALLOWED:
        raise EvidenceError("source not allowed")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    req = urllib.request.Request(url, headers={"Accept": "application/geo+json"})
    with opener.open(req, timeout=20) as response:
        raw = response.read(1_000_001)
    if len(raw) > 1_000_000:
        raise EvidenceError("source too large")
    return raw


def query(home, request_id=""):
    output = subprocess.run([live_worker.KEY, "query", "-home", home, "-remote",
                             live_worker.REMOTE, "-data", PACKAGE + ":" + request_id, "vm/qrender"],
                            capture_output=True, text=True, check=True, timeout=30).stdout
    if "data: " not in output:
        raise EvidenceError("missing realm data")
    state = {}
    for line in output.split("data: ", 1)[1].splitlines():
        name, sep, value = line.partition("=")
        if not sep or name in state:
            raise EvidenceError("invalid realm data")
        state[name] = value
    expected = {"id", "state", "key", "requester", "requester_kind", "fulfiller",
                "deadline_height", "source", "clause", "source_sha256", "generated_ms",
                "prompt_sha256", "mode", "model", "independent", "model_decision",
                "answer_hex", "accepted", "requests"}
    if set(state) != expected:
        raise EvidenceError("unexpected realm configuration")
    if state["id"] != "0" and (state["source"] not in ALLOWED
                               or ALLOWED[state["source"]] != state["clause"]):
        raise EvidenceError("unexpected source configuration")
    return state


def fulfill(home, request_id, source_digest, generated, prompt_digest, mode, expected, observed, answer):
    args = [request_id, source_digest, str(generated), prompt_digest, mode, expected, observed, answer.encode().hex()]
    account = os.environ.get("REALM_LAB_WORKER_ACCOUNT", "devtest")
    command = [live_worker.KEY, "maketx", "call", "-home", home, "-insecure-password-stdin",
               "-pkgpath", PACKAGE, "-func", "Fulfill"]
    for arg in args:
        command += ["-args", arg]
    command += ["-gas-fee", "2000000ugnot", "-gas-wanted", "20000000", "-simulate", "skip",
                "-broadcast", "-chainid", "realm-ai-local", "-remote", live_worker.REMOTE, account]
    completed = subprocess.run(command, input="realm-lab-test-only\n", text=True,
                               capture_output=True, timeout=60)
    output = completed.stdout + completed.stderr
    height = re.search(r"HEIGHT:\s+([1-9]\d*)", output)
    tx = re.search(r"TX HASH:\s+(\S+)", output)
    if completed.returncode or not height or not tx:
        raise EvidenceError("fulfillment transaction failed")
    return {"height": int(height.group(1)), "tx_hash": tx.group(1)}


def relay(state, source_digest, prompt_digest, raw, now_ms, mode, infer, submit):
    if state["state"] != "pending" or not re.fullmatch(r"[1-9]\d*", state["id"]):
        raise EvidenceError("no pending request")
    if digest(raw) != source_digest:
        raise EvidenceError("snapshot hash mismatch")
    if state["source"] not in ALLOWED or ALLOWED[state["source"]] != state["clause"]:
        raise EvidenceError("unexpected source configuration")
    facts = validate_source(raw, state["source"], now_ms)
    prompt = make_prompt(state["clause"], state["source"], facts)
    if digest(prompt.encode()) != prompt_digest:
        raise EvidenceError("prompt hash mismatch")
    response = validate_answer(infer(prompt))
    if response.get("outcome") != "response":
        return response
    answer = response["content"]
    transaction = submit(state["id"], source_digest, facts["generated_ms"], prompt_digest, mode,
                         facts["decision"], response["decision"], answer)
    return {**response, "source_sha256": source_digest, "prompt_sha256": prompt_digest,
            "facts": facts, "match": response["decision"] == facts["decision"],
            "transaction": transaction}


def main():
    if sys.argv[1:] == ["--prepare"]:
        print(json.dumps(prepare(SOURCE, fetch_source(SOURCE), int(time.time() * 1000)), ensure_ascii=True))
        return 0
    if len(sys.argv) != 4 or sys.argv[1] not in ("--fixture", "--live"):
        raise SystemExit("Use --prepare or --fixture/--live with source and prompt hashes.")
    mode, source_digest, prompt_digest = sys.argv[1:]
    home = os.environ.get("REALM_LAB_TEST_HOME")
    if not home:
        raise EvidenceError("missing isolated test keybase")
    raw = snapshot_path(source_digest).read_bytes()
    state = query(home)
    if mode == "--fixture":
        facts = validate_source(raw, state["source"], int(time.time() * 1000))
        response = json.dumps({"decision": facts["decision"], "reason": "USGS fixture evidence."})
        infer = lambda prompt: {"outcome": "response", "content": response,
                                "model": MODEL, "source": "fixture"}
    else:
        raw_key = pathlib.Path("/root/apart/.env").read_text()
        keys = re.findall(r"(?<![A-Za-z0-9])sk-or-v1-[0-9a-f]{64}(?![A-Za-z0-9])", raw_key)
        if len(keys) != 1:
            raise EvidenceError("cannot identify exactly one OpenRouter key")
        infer = lambda prompt: live_worker.provider_result(prompt, keys[0])
    result = relay(state, source_digest, prompt_digest, raw, int(time.time() * 1000), mode[2:], infer,
                   lambda *args: fulfill(home, *args))
    print(json.dumps(result, ensure_ascii=True))
    return 0 if result["outcome"] == "response" else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (EvidenceError, OSError, subprocess.SubprocessError) as exc:
        print(json.dumps({"outcome": "evidence_error", "message": str(exc)}))
        raise SystemExit(1)
