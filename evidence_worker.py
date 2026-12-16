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
SOURCE_PREFIX = "https://earthquake.usgs.gov/earthquakes/feed/"
SOURCE = SOURCE_PREFIX + "v1.0/summary/4.5_day.geojson"
SOURCE_M25 = SOURCE_PREFIX + "v1.0/summary/2.5_day.geojson"
# One number decides, one number is printed, one number is in the clause the realm
# renders and the worker cross-checks. Derived from THRESHOLD so they cannot drift.
THRESHOLD = Decimal("5.5")
CLAUSE = ("Review if any cited USGS worldwide past-day feed contains an earthquake "
          "of magnitude " + str(THRESHOLD) + " or greater.")
PACKAGE = "gno.land/r/realm-ai-lab/evidence"
MAX_AGE_MS = 15 * 60 * 1000
MAX_ANSWER_BYTES = 2000


class EvidenceError(Exception):
    pass


def digest(data):
    return hashlib.sha256(data).hexdigest()


def valid_source(source):
    return len(source) <= 200 and source.startswith(SOURCE_PREFIX)


def parse_sources(text):
    sources = [part.strip() for part in text.split(",") if part.strip()]
    if not 1 <= len(sources) <= 3:
        raise EvidenceError("source count must be between 1 and 3")
    if len(set(sources)) != len(sources):
        raise EvidenceError("duplicate source")
    for source in sources:
        if not valid_source(source):
            raise EvidenceError("source not allowed")
    return sources


def validate_source(raw, source, now_ms):
    if not valid_source(source):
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
    qualified = sum(1 for magnitude in magnitudes if magnitude >= THRESHOLD)
    return {"generated_ms": generated, "event_count": count,
            "qualifying_count": qualified,
            "maximum_magnitude": str(max(magnitudes)) if magnitudes else None,
            "decision": "review" if qualified else "no_review"}


def evidence_items(sources, raws, now_ms):
    # The rules for a source list live in parse_sources; re-check through it so a
    # change there reaches the production path instead of only the tests.
    checked = parse_sources(",".join(sources))
    if len(checked) != len(sources) or len(sources) != len(raws):
        raise EvidenceError("source list does not match payloads")
    items = []
    for index, (source, raw) in enumerate(zip(checked, raws), start=1):
        facts = validate_source(raw, source, now_ms)
        items.append({"id": "S" + str(index), "source": source, "raw": raw,
                      "facts": facts, "text": raw.decode("utf-8", "replace")})
    return items


def combined_decision(items):
    return "review" if any(item["facts"]["decision"] == "review" for item in items) else "no_review"


def oldest_generated(items):
    return min(item["facts"]["generated_ms"] for item in items)


def make_prompt(items):
    lines = []
    for item in items:
        facts = item["facts"]
        stamp = datetime.datetime.fromtimestamp(
            facts["generated_ms"] / 1000, datetime.timezone.utc
        ).isoformat()
        lines.append(
            f"{item['id']}: {item['source']} generated {stamp}; events {facts['event_count']}; "
            f"magnitude {THRESHOLD} or greater {facts['qualifying_count']}; "
            f"maximum magnitude {facts['maximum_magnitude']}")
    return (
        "Evaluate this hypothetical clause using only the stated facts. "
        "Return a JSON object with exactly three keys: decision, reason, citations. "
        "decision must be review or no_review; reason must briefly mention USGS; "
        "citations must hold one entry per source you rely on, each with id (S1 to Sn) "
        "and quote, where quote is an exact substring of that source's published text, "
        "5 to 200 characters. "
        "Do not recommend payment or claim independent source verification.\n"
        "Clause: " + CLAUSE + "\n" + "\n".join(lines))


def normalize(text):
    return "".join(str(text).split())


def validate_answer(response, items):
    if response.get("outcome") != "response":
        return response
    try:
        if (response.get("model") != MODEL or not isinstance(response.get("content"), str)
            or len(response["content"].encode()) > MAX_ANSWER_BYTES):
            raise EvidenceError("invalid model")
        value = json.loads(response["content"])
        if not isinstance(value, dict) or set(value) != {"decision", "reason", "citations"}:
            raise EvidenceError("invalid model answer")
        if (value["decision"] not in ("review", "no_review") or
            not isinstance(value["reason"], str) or not 1 <= len(value["reason"]) <= 300 or
            "usgs" not in value["reason"].lower()):
            raise EvidenceError("invalid model answer")
        citations = value["citations"]
        if not isinstance(citations, list) or not 1 <= len(citations) <= len(items):
            raise EvidenceError("invalid citations")
        seen = set()
        for citation in citations:
            if not isinstance(citation, dict) or set(citation) != {"id", "quote"}:
                raise EvidenceError("invalid citation")
            identifier, quote = citation["id"], citation["quote"]
            if not isinstance(quote, str) or not 5 <= len(quote) <= 200:
                raise EvidenceError("invalid quote length")
            # Whitespace is not evidence: normalize() removes all of it, so a blank
            # quote becomes "" and "" is a substring of every source. The quote has
            # to carry at least the same five characters once that whitespace is gone.
            normalized = normalize(quote)
            if len(normalized) < 5:
                raise EvidenceError("quote has no content")
            if identifier in seen:
                raise EvidenceError("duplicate citation id")
            seen.add(identifier)
            cited = next((item for item in items if item["id"] == identifier), None)
            if cited is None:
                raise EvidenceError("unknown citation id")
            if normalized not in normalize(cited["text"]):
                raise EvidenceError("citation quote not found in source")
    except (ValueError, KeyError, TypeError, EvidenceError):
        return {"outcome": "invalid_model_answer"}
    return {**response, "decision": value["decision"], "citations": len(citations)}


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


def prepare(sources, raws, now_ms):
    items = evidence_items(sources, raws, now_ms)
    for item in items:
        retain(snapshot_path(digest(item["raw"])), item["raw"])
    prompt = make_prompt(items)
    prompt_digest = digest(prompt.encode())
    retain(EVIDENCE / ("prompt-" + prompt_digest + ".txt"), prompt.encode())
    return {"sources": [item["source"] for item in items],
            "source_sha256": [digest(item["raw"]) for item in items],
            "facts": [item["facts"] for item in items],
            "decision": combined_decision(items),
            "generated_ms": oldest_generated(items),
            "prompt_sha256": prompt_digest, "prompt": prompt}


def fetch_source(url=SOURCE):
    if not valid_source(url):
        raise EvidenceError("source not allowed")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    req = urllib.request.Request(url, headers={"Accept": "application/geo+json"})
    with opener.open(req, timeout=20) as response:
        raw = response.read(1_000_001)
    if len(raw) > 1_000_000:
        raise EvidenceError("source too large")
    return raw


def sources_of(state):
    count = int(state.get("source_count", "0"))
    return [state["source_" + str(index)] for index in range(1, count + 1)]


def query(home, request_id=""):
    output = subprocess.run([live_worker.KEY, "query", "-home", home, "-remote",
                             live_worker.REMOTE, "-data", PACKAGE + ":" + request_id, "vm/qrender"],
                            capture_output=True, text=True, check=True, timeout=30).stdout
    return parse_render(output)


def parse_render(output):
    """Turn a vm/qrender answer into the job state, refusing an unexpected shape."""
    if "data: " not in output:
        raise EvidenceError("missing realm data")
    state = {}
    for line in output.split("data: ", 1)[1].splitlines():
        name, sep, value = line.partition("=")
        if not sep or name in state:
            raise EvidenceError("invalid realm data")
        state[name] = value
    expected = {"id", "state", "key", "requester", "requester_kind", "fulfiller",
                "deadline_height", "clause", "source_count", "generated_ms",
                "prompt_sha256", "mode", "model", "independent", "model_decision",
                "citation_count", "answer_hex", "accepted", "requests"}
    for index in range(1, int(state.get("source_count", "0")) + 1):
        expected |= {"source_" + str(index), "source_sha256_" + str(index)}
    if set(state) != expected:
        raise EvidenceError("unexpected realm configuration")
    if state["clause"] != CLAUSE:
        raise EvidenceError("unexpected clause")
    if state["model"] != MODEL:
        # The realm renders its own constant; a worker that does not compare it
        # records a provenance value nobody verified.
        raise EvidenceError("unexpected model")
    if state["id"] != "0":
        for source in sources_of(state):
            if not valid_source(source):
                raise EvidenceError("source not allowed")
    return state


def fulfill(home, request_id, digests, generated, prompt_digest, mode, expected, observed, citations, answer):
    args = [request_id, ",".join(digests), str(generated), prompt_digest, mode, expected,
            observed, str(citations), answer.encode().hex()]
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


def relay(state, source_digests, prompt_digest, raws, now_ms, mode, infer, submit):
    if state["state"] != "pending" or not re.fullmatch(r"[1-9]\d*", state["id"]):
        raise EvidenceError("no pending request")
    sources = sources_of(state)
    if len(sources) != len(raws) or len(sources) != len(source_digests):
        raise EvidenceError("source list does not match snapshots")
    for source, pinned, raw in zip(sources, source_digests, raws):
        if not valid_source(source):
            raise EvidenceError("source not allowed")
        if digest(raw) != pinned:
            raise EvidenceError("snapshot hash mismatch")
    items = evidence_items(sources, raws, now_ms)
    prompt = make_prompt(items)
    if digest(prompt.encode()) != prompt_digest:
        raise EvidenceError("prompt hash mismatch")
    response = validate_answer(infer(prompt), items)
    if response.get("outcome") != "response":
        return response
    pinned = [digest(item["raw"]) for item in items]
    expected = combined_decision(items)
    transaction = submit(state["id"], pinned, oldest_generated(items), prompt_digest, mode,
                         expected, response["decision"], response["citations"],
                         response["content"])
    return {**response, "source_sha256": pinned, "prompt_sha256": prompt_digest,
            "facts": [item["facts"] for item in items],
            "match": response["decision"] == expected, "transaction": transaction}


def requested_sources(argv):
    """The feeds a prepare run was asked for. None means the primary feed."""
    return list(argv) if argv else [SOURCE]


def parse_request_id(argv):
    """`--id N` names the job to act on. Without it the worker takes the newest.

    A restarted keeper can leave two jobs pending; a worker that can only read the
    newest one acts on the wrong job, and the older one waits for its deadline.
    """
    argv = list(argv)
    if "--id" not in argv:
        return "", argv
    at = argv.index("--id")
    if at + 1 >= len(argv):
        raise EvidenceError("--id needs a value")
    return argv[at + 1], argv[:at] + argv[at + 2:]


def main():
    if sys.argv[1:2] == ["--prepare"]:
        # A job names its own feeds, so prepare takes them: fetching only the
        # 4.5-day feed would leave every job on the second allowlisted feed
        # unpreparable.
        sources = requested_sources(sys.argv[2:])
        print(json.dumps(prepare(sources, [fetch_source(source) for source in sources],
                                 int(time.time() * 1000)), ensure_ascii=True))
        return 0
    request_id, argv = parse_request_id(sys.argv[1:])
    if len(argv) != 3 or argv[0] not in ("--fixture", "--live"):
        raise SystemExit("Use --prepare or --fixture/--live with source and prompt hashes.")
    mode, digest_value, prompt_digest = argv
    home = os.environ.get("REALM_LAB_TEST_HOME")
    if not home:
        raise EvidenceError("missing isolated test keybase")
    state = query(home, request_id)
    raws = [snapshot_path(item).read_bytes() for item in digest_value.split(",")]
    if mode == "--fixture":
        items = evidence_items(sources_of(state), raws, int(time.time() * 1000))
        citations = []
        for item in items:
            match = re.search(r'"mag":\s*[0-9.]+', item["text"])
            quote = match.group(0) if match else item["text"][:60]
            citations.append({"id": item["id"], "quote": quote})
        response = json.dumps({
            "decision": combined_decision(items),
            "reason": "USGS fixture evidence.",
            "citations": citations,
        })
        infer = lambda prompt: {"outcome": "response", "content": response,
                                "model": MODEL, "source": "fixture"}
    else:
        raw_key = pathlib.Path("/root/apart/.env").read_text()
        keys = re.findall(r"(?<![A-Za-z0-9])sk-or-v1-[0-9a-f]{64}(?![A-Za-z0-9])", raw_key)
        if len(keys) != 1:
            raise EvidenceError("cannot identify exactly one OpenRouter key")
        infer = lambda prompt: live_worker.provider_result(prompt, keys[0])
    result = relay(state, digest_value.split(","), prompt_digest, raws,
                   int(time.time() * 1000), mode[2:], infer,
                   lambda *args: fulfill(home, *args))
    print(json.dumps(result, ensure_ascii=True))
    return 0 if result["outcome"] == "response" else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (EvidenceError, OSError, subprocess.SubprocessError) as exc:
        print(json.dumps({"outcome": "evidence_error", "message": str(exc)}))
        raise SystemExit(1)
