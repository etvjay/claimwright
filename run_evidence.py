#!/usr/bin/env python3
"""Run the authorization and evidence battery; --live performs one paid request."""

import argparse
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

import evidence_worker as worker
import scheduler
from run_offline import KEY, NODE, PASSWORD, REMOTE, ROOT, SOURCE, invoke

PASSWORD_INPUT = PASSWORD + "\n"


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fixture", action="store_true")
    mode.add_argument("--live", nargs=2, metavar=("SOURCE_SHA256", "PROMPT_SHA256"))
    # The paid path names its feeds too: a live run against a two-feed job must be
    # able to carry both approved digests, or the job cannot be fulfilled at all.
    parser.add_argument("--sources", metavar="URL[,URL]",
                        default=None, help="approved feeds, in digest order")
    args = parser.parse_args()

    if args.fixture:
        generated = int(time.time() * 1000)
        raw = json.dumps({
            "type": "FeatureCollection",
            "metadata": {"generated": generated, "count": 2,
                         "url": worker.SOURCE, "status": 200},
            "features": [{"properties": {"mag": mag, "time": generated - 1000}}
                         for mag in (5.4, 5.5)],
        }).encode()
        prepared = worker.prepare([worker.SOURCE], [raw], generated)
        source_sha, prompt_sha = prepared["source_sha256"][0], prepared["prompt_sha256"]
        sources, digests, digest_arg = [worker.SOURCE], [source_sha], source_sha
        worker_mode = "fixture"
    else:
        prompt_sha = args.live[1]
        if not re.fullmatch(r"[0-9a-f]{64}", prompt_sha):
            raise RuntimeError("invalid approved prompt hash")
        digests = [item.strip() for item in args.live[0].split(",") if item.strip()]
        sources = [item.strip() for item in (args.sources or worker.SOURCE).split(",")
                   if item.strip()]
        if len(sources) != len(digests):
            raise RuntimeError("approved digests do not match the approved feeds")
        for source, digest in zip(sources, digests):
            if not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise RuntimeError("invalid approved source hash")
            raw = worker.snapshot_path(digest).read_bytes()
            if worker.digest(raw) != digest:
                raise RuntimeError("snapshot does not match approved hash")
            worker.validate_source(raw, source, int(time.time() * 1000))
        source_sha, digest_arg = digests[0], ",".join(digests)
        worker_mode = "live"

    with socket.socket() as sock:
        if sock.connect_ex(("127.0.0.1", 36657)) == 0:
            raise RuntimeError("localhost port 36657 is already in use")
    source = (SOURCE / "gno.land/pkg/integration/node_testing.go").read_text()
    seed = re.search(r'DefaultAccount_Seed\s*=\s*"([^"]+)"', source)
    if not seed:
        raise RuntimeError("upstream public test fixture not found")

    with tempfile.TemporaryDirectory(prefix="realm-evidence-test-") as home:
        invoke([KEY, "add", "-home", home, "-recover", "-nobackup",
                "-insecure-password-stdin", "devtest"],
               text_input=seed.group(1) + "\n" + PASSWORD + "\n" + PASSWORD + "\n")
        mnemonic = invoke([KEY, "generate"]).strip()
        invoke([KEY, "add", "-home", home, "-recover", "-nobackup",
                "-insecure-password-stdin", "worker"],
               text_input=mnemonic + "\n" + PASSWORD + "\n" + PASSWORD + "\n")
        listing = invoke([KEY, "list", "-home", home])
        requester = re.search(r"devtest .*addr: (g1[a-z0-9]+)", listing)
        fulfiller = re.search(r"worker .*addr: (g1[a-z0-9]+)", listing)
        if not requester or not fulfiller:
            raise RuntimeError("disposable keys were not created")
        requester_addr, fulfiller_addr = requester.group(1), fulfiller.group(1)

        env = os.environ.copy()
        env.update({"GNOROOT": str(SOURCE), "REALM_LAB_TEST_HOME": home,
                    "REALM_LAB_WORKER_ACCOUNT": "worker"})
        os.environ["REALM_LAB_WORKER_ACCOUNT"] = "worker"
        node = subprocess.Popen([
            NODE, "-root", str(SOURCE), "-home", home, "-no-watch", "-no-web",
            "-no-examples", "-unsafe-api=false", "-node-rpc-listener", REMOTE,
            "-chain-id", "realm-ai-local",
        ], cwd=ROOT / "evidence_gateway", env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        results = []

        def check(name, condition, detail=""):
            results.append((name, bool(condition)))
            print(f"CASE {name} {'PASS' if condition else 'FAIL'}"
                  + (f": {detail}" if detail else ""), flush=True)

        try:
            deadline = time.monotonic() + 30
            while True:
                if node.poll() is not None:
                    raise RuntimeError("local node exited before readiness")
                try:
                    with urllib.request.urlopen("http://" + REMOTE + "/status", timeout=1) as response:
                        network = json.load(response)["result"]["node_info"]["network"]
                    if network != "realm-ai-local":
                        raise RuntimeError("unexpected local chain identity")
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise RuntimeError("local node did not become ready")
                    time.sleep(0.1)
            print("chain:", network, flush=True)

            while True:
                try:
                    initial = worker.query(home)
                    break
                except subprocess.CalledProcessError as exc:
                    if "package not found" not in (exc.stdout or "") + (exc.stderr or ""):
                        raise RuntimeError("realm query failed") from exc
                    if node.poll() is not None or time.monotonic() >= deadline:
                        raise RuntimeError("local realm did not become ready") from exc
                    time.sleep(0.1)

            def render(path=""):
                output = invoke([KEY, "query", "-home", home, "-remote", REMOTE,
                                 "-data", worker.PACKAGE + ":" + path, "vm/qrender"])
                return output.split("data: ", 1)[1].strip() if "data: " in output else output.strip()

            def tx(function, *params, account="devtest", expected=0):
                command = [KEY, "maketx", "call", "-home", home, "-insecure-password-stdin",
                           "-pkgpath", worker.PACKAGE, "-func", function]
                for param in params:
                    command += ["-args", param]
                command += ["-gas-fee", "2000000ugnot", "-gas-wanted", "20000000",
                            "-simulate", "skip", "-broadcast", "-chainid", "realm-ai-local",
                            "-remote", REMOTE, account]
                output = invoke(command, text_input=PASSWORD_INPUT, expected=expected)
                height = re.search(r"HEIGHT:\s+([1-9]\d*)", output)
                return output, int(height.group(1)) if height else None

            def send(to, amount):
                command = [KEY, "maketx", "send", "-home", home, "-insecure-password-stdin",
                           "-to", to, "-send", amount, "-gas-fee", "2000000ugnot",
                           "-gas-wanted", "20000000", "-simulate", "skip", "-broadcast",
                           "-chainid", "realm-ai-local", "-remote", REMOTE, "devtest"]
                output = invoke(command, text_input=PASSWORD_INPUT)
                height = re.search(r"HEIGHT:\s+([1-9]\d*)", output)
                if not height:
                    raise RuntimeError("funding or padding transaction failed")
                return int(height.group(1))

            def unchanged(job_id, before):
                return worker.query(home, job_id) == before

            def advance_past(deadline_height):
                height = 0
                for _ in range(6):
                    height = send(requester_addr, "1ugnot")
                    if height > deadline_height:
                        return height
                raise RuntimeError("could not advance the chain past the deadline")

            check("initial-state", initial["id"] == "0" and initial["requests"] == "0"
                  and initial["accepted"] == "0", json.dumps(initial))

            send(fulfiller_addr, "5000000000ugnot")
            print("funded disposable fulfiller from the public development account", flush=True)

            tx("Request", "", ",".join(sources), fulfiller_addr, "30")
            job1 = worker.query(home, "1")
            check("request-records-authorization",
                  job1["state"] == "pending" and job1["requester"] == requester_addr
                  and job1["fulfiller"] == fulfiller_addr
                  and int(job1["deadline_height"]) > 0,
                  json.dumps({k: job1[k] for k in
                              ("id", "state", "requester", "fulfiller", "deadline_height")}))

            if worker_mode == "live":
                completed = subprocess.run(
                    [sys.executable, str(ROOT / "evidence_worker.py"), "--live", digest_arg, prompt_sha],
                    capture_output=True, text=True, timeout=120, env=env,
                )
                print("worker result:", completed.stdout.strip(), flush=True)
                if completed.returncode:
                    raise RuntimeError("live evidence worker did not fulfill the request")
                result = json.loads(completed.stdout)
            else:
                forged = tx("Fulfill", "1", source_sha, job1["generated_ms"] or str(generated),
                            prompt_sha, "fixture", "review", "review", "1",
                            json.dumps({"decision": "review", "reason": "USGS fixture evidence."}).encode().hex(),
                            account="devtest", expected=1)
                check("unauthorized-fulfiller-rejected",
                      "unauthorized fulfiller" in forged[0] and unchanged("1", job1),
                      "requester key rejected: unauthorized fulfiller")

                unknown = tx("Fulfill", "99", source_sha, str(generated), prompt_sha, "fixture",
                             "review", "review", "1",
                             json.dumps({"decision": "review", "reason": "USGS fixture evidence."}).encode().hex(),
                             account="worker", expected=1)
                check("unknown-request-rejected",
                      "unknown request" in unknown[0] and unchanged("1", job1),
                      "unknown request id rejected")

                completed = subprocess.run(
                    [sys.executable, str(ROOT / "evidence_worker.py"), "--fixture",
                     digest_arg, prompt_sha],
                    capture_output=True, text=True, timeout=90, env=env,
                )
                print("worker result:", completed.stdout.strip(), flush=True)
                if completed.returncode:
                    raise RuntimeError("fixture evidence worker did not fulfill the request: " + " ".join((completed.stdout + completed.stderr).split())[:400])
                result = json.loads(completed.stdout)

            job1_after = worker.query(home, "1")
            check("authorized-fulfillment-accepted",
                  job1_after["state"] == "fulfilled" and job1_after["accepted"] == "1"
                  and job1_after["source_sha256_1"] == digests[0]
                  and job1_after["prompt_sha256"] == prompt_sha
                  and job1_after["mode"] == worker_mode
                  and bytes.fromhex(job1_after["answer_hex"]).decode() == result["content"]
                  and job1_after["independent"] == result["facts"][0]["decision"]
                  and job1_after["model_decision"] == result["decision"],
                  json.dumps({k: job1_after[k] for k in
                              ("id", "state", "mode", "independent", "model_decision", "accepted")}))

            duplicate = tx("Fulfill", "1", source_sha, job1_after["generated_ms"], prompt_sha,
                           worker_mode, job1_after["independent"], job1_after["model_decision"], "1",
                           job1_after["answer_hex"], account="worker", expected=1)
            check("duplicate-rejected",
                  "request is not pending" in duplicate[0] and unchanged("1", job1_after),
                  "duplicate left accepted state unchanged")

            tx("Request", "", worker.SOURCE, fulfiller_addr, "1")
            late = worker.query(home, "2")
            advance_past(int(late["deadline_height"]))
            late_attempt = tx("Fulfill", "2", source_sha, str(generated), prompt_sha, "fixture",
                              "review", "review", "1",
                              json.dumps({"decision": "review", "reason": "USGS fixture evidence."}).encode().hex(),
                              account="worker", expected=1)
            check("late-result-rejected",
                  "deadline passed" in late_attempt[0] and unchanged("2", late),
                  "result submitted after deadline_height was rejected")

            tx("Expire", "2")
            expired = worker.query(home, "2")
            expired_attempt = tx("Fulfill", "2", source_sha, str(generated), prompt_sha, "fixture",
                                 "review", "review", "1",
                                 json.dumps({"decision": "review", "reason": "USGS fixture evidence."}).encode().hex(),
                                 account="worker", expected=1)
            check("expire-then-reject",
                  expired["state"] == "expired" and "request is not pending" in expired_attempt[0]
                  and unchanged("2", expired), "expired request cannot be fulfilled")

            tx("Request", "", ",".join(sources), fulfiller_addr, "30")
            tx("Cancel", "3")
            canceled = worker.query(home, "3")
            canceled_attempt = tx("Fulfill", "3", source_sha, str(generated), prompt_sha, "fixture",
                                  "review", "review", "1",
                                  json.dumps({"decision": "review", "reason": "USGS fixture evidence."}).encode().hex(),
                                  account="worker", expected=1)
            check("cancel-then-reject",
                  canceled["state"] == "canceled" and "request is not pending" in canceled_attempt[0]
                  and unchanged("3", canceled), "canceled request cannot be fulfilled")

            tx("Request", "", ",".join(sources), fulfiller_addr, "30")
            job4 = worker.query(home, "4")
            trespass = tx("Cancel", "4", account="worker", expected=1)
            check("non-requester-cancel-rejected",
                  "only the requester may cancel" in trespass[0] and unchanged("4", job4),
                  "fulfiller key cannot cancel the requester's job")

            worker.fulfill(home, "4", [source_sha], str(generated), prompt_sha, "fixture",
                           "review", "no_review", 1,
                           json.dumps({"decision": "no_review",
                                       "reason": "USGS fixture disagreement."}))
            disputed = worker.query(home, "4")
            check("mismatch-disputed",
                  disputed["state"] == "disputed" and disputed["accepted"] == "1"
                  and disputed["independent"] == "review"
                  and disputed["model_decision"] == "no_review"
                  and bytes.fromhex(disputed["answer_hex"]).decode()
                  == json.dumps({"decision": "no_review", "reason": "USGS fixture disagreement."}),
                  json.dumps({k: disputed[k] for k in
                              ("id", "state", "independent", "model_decision", "accepted")}))

            check("render-not-found", render("99") == "not found", render("99"))

            relay_script = os.path.join(home, "relay.gno")
            with open(relay_script, "w") as handle:
                handle.write(
                    "package main\n\n"
                    'import "gno.land/r/realm-ai-lab/evidence"\n\n'
                    "func main(cur realm) {\n"
                    f'\tevidence.Request(cross(cur), "", "{worker.SOURCE}", "{fulfiller_addr}", 30)\n'
                    "}\n")
            relayed = invoke([KEY, "maketx", "run", "-home", home, "-insecure-password-stdin",
                              "-gas-fee", "2000000ugnot", "-gas-wanted", "20000000",
                              "-simulate", "skip", "-broadcast", "-chainid", "realm-ai-local",
                              "-remote", REMOTE, "devtest", relay_script],
                             text_input=PASSWORD_INPUT, expected=1)
            check("relayed-call-rejected",
                  "caller must be the transaction signer" in relayed
                  and worker.query(home, "4") == disputed,
                  "observed: " + " ".join(relayed.split())[:600])

            probe_script = os.path.join(home, "probe.gno")
            with open(probe_script, "w") as handle:
                handle.write(
                    "package main\n\n"
                    'import "gno.land/r/realm-ai-lab/evidence"\n\n'
                    "func main(cur realm) {\n"
                    f'\tevidence.Request(cur, "", "{worker.SOURCE}", "{fulfiller_addr}", 30)\n'
                    "}\n")
            probe = subprocess.run(
                [KEY, "maketx", "run", "-home", home, "-insecure-password-stdin",
                 "-gas-fee", "2000000ugnot", "-gas-wanted", "20000000", "-simulate", "skip",
                 "-broadcast", "-chainid", "realm-ai-local", "-remote", REMOTE,
                 "devtest", probe_script],
                input=PASSWORD_INPUT, text=True, capture_output=True, timeout=60)
            probe_output = " ".join((probe.stdout + probe.stderr).split())
            check("non-crossing-relay-rejected-by-vm",
                  probe.returncode != 0
                  and "cannot cur-call to external realm function" in probe_output
                  and worker.query(home, "4") == disputed
                  and worker.query(home)["requests"] == "4",
                  "VM rejected the call; no fifth request was created")
            print("PROBE realm state:", json.dumps(worker.query(home)), flush=True)

            consumer_script = os.path.join(home, "consumer.gno")
            with open(consumer_script, "w") as handle:
                handle.write(
                    "package main\n\n"
                    'import "gno.land/r/realm-ai-lab/evidence"\n\n'
                    "func main(cur realm) {\n"
                    f'\tid := evidence.RequestFromRealm(cross(cur), "", "{worker.SOURCE}", "{fulfiller_addr}", 30)\n'
                    '\tif evidence.Status(cross(cur), id).State != "pending" {\n'
                    '\t\tpanic("unexpected status")\n'
                    "\t}\n"
                    "}\n")
            created = invoke([KEY, "maketx", "run", "-home", home, "-insecure-password-stdin",
                              "-gas-fee", "2000000ugnot", "-gas-wanted", "20000000",
                              "-simulate", "skip", "-broadcast", "-chainid", "realm-ai-local",
                              "-remote", REMOTE, "devtest", consumer_script],
                             text_input=PASSWORD_INPUT)
            realm_id = worker.query(home)["requests"]
            realm_job = worker.query(home, realm_id)
            check("realm-creates-job",
                  "HEIGHT:" in created and realm_job["state"] == "pending"
                  and realm_job["requester_kind"] == "realm",
                  json.dumps({k: realm_job[k] for k in
                              ("id", "state", "requester", "requester_kind")})
                  + " (a run realm carries the signer's address by derivation)")

            worker.fulfill(home, realm_id, [source_sha], str(generated), prompt_sha, "fixture",
                           "review", "review", 1,
                           json.dumps({"decision": "review",
                                       "reason": "USGS fixture evidence."}))
            realm_done = worker.query(home, realm_id)
            check("worker-fulfills-realm-job",
                  realm_done["state"] == "fulfilled" and realm_done["accepted"] == "2",
                  json.dumps({k: realm_done[k] for k in ("id", "state", "accepted")}))

            reader_script = os.path.join(home, "reader.gno")
            with open(reader_script, "w") as handle:
                handle.write(
                    "package main\n\n"
                    'import "gno.land/r/realm-ai-lab/evidence"\n\n'
                    "func main(cur realm) {\n"
                    f"\ts := evidence.Status(cross(cur), {realm_id})\n"
                    '\tif s.State != "fulfilled" || s.Citations != 1 {\n'
                    '\t\tpanic("unexpected status")\n'
                    "\t}\n"
                    f'\tif s.SourceDigest != "{digests[0]}" {{\n'
                    '\t\tpanic("unexpected source digest")\n'
                    "\t}\n"
                    "}\n")
            read_back = invoke([KEY, "maketx", "run", "-home", home, "-insecure-password-stdin",
                                "-gas-fee", "2000000ugnot", "-gas-wanted", "20000000",
                                "-simulate", "skip", "-broadcast", "-chainid", "realm-ai-local",
                                "-remote", REMOTE, "devtest", reader_script],
                               text_input=PASSWORD_INPUT)
            read_state = worker.query(home, realm_id)
            check("realm-reads-result",
                  "HEIGHT:" in read_back and read_state == realm_done,
                  "a second run realm read state=fulfilled, the citation count and the "
                  "source digest, and the read wrote nothing")

            m25_generated = int(time.time() * 1000)
            m25_raw = json.dumps({
                "type": "FeatureCollection",
                "metadata": {"generated": m25_generated, "count": 2,
                             "url": worker.SOURCE_M25, "status": 200},
                "features": [{"properties": {"mag": mag, "time": m25_generated - 1000}}
                             for mag in (4.0, 5.6)],
            }).encode()
            m25 = worker.prepare([worker.SOURCE_M25], [m25_raw], m25_generated)
            tx("Request", "", worker.SOURCE_M25, fulfiller_addr, "30")
            adapted = worker.query(home)
            adapter_run = subprocess.run(
                [sys.executable, str(ROOT / "evidence_worker.py"), "--fixture",
                 m25["source_sha256"][0], m25["prompt_sha256"]],
                capture_output=True, text=True, timeout=90, env=env)
            adapted_done = worker.query(home)
            check("source-adapter-m25",
                  adapted["source_1"] == worker.SOURCE_M25
                  and adapted["source_count"] == "1"
                  and "magnitude 5.5" in adapted["clause"]
                  and adapter_run.returncode == 0
                  and adapted_done["state"] == "fulfilled"
                  and adapted_done["source_sha256_1"] == m25["source_sha256"][0]
                  and adapted_done["independent"] == "review",
                  json.dumps({k: adapted_done[k] for k in
                              ("id", "state", "source_1", "citation_count",
                               "independent")}))

            blocked_source = tx("Request", "", "https://example.com/feed.json",
                                fulfiller_addr, "30", expected=1)
            check("source-not-allowed-rejected",
                  "source not allowed" in blocked_source[0]
                  and worker.query(home) == adapted_done,
                  "an unlisted source was refused without changing state")

            forged_source = tx("Request", "", worker.SOURCE + "\nstate=fulfilled",
                               fulfiller_addr, "30", expected=1)
            check("source-newline-rejected",
                  "source not allowed" in forged_source[0]
                  and worker.query(home) == adapted_done,
                  "a source carrying a newline was refused instead of forging a render line")

            window = scheduler.window_id(60, generated // 1000)
            tx("Request", window, worker.SOURCE, fulfiller_addr, "30")
            window_job = worker.query(home)
            worker.fulfill(home, window_job["id"], [source_sha], str(generated), prompt_sha,
                           "fixture", "review", "review", 1,
                           json.dumps({"decision": "review",
                                       "reason": "USGS fixture evidence."}))
            window_done = worker.query(home)
            replay = tx("Request", window, worker.SOURCE, fulfiller_addr, "30", expected=1)
            check("scheduler-window-replay-rejected",
                  window_job["key"] == window and window_done["state"] == "fulfilled"
                  and "window already requested" in replay[0]
                  and worker.query(home) == window_done,
                  "a second tick for window " + window + " was refused")

            # K3: two ticks, two windows, two jobs, each fulfilled. The replay above
            # proves the duplicate is refused; this proves the next window still opens.
            next_window = scheduler.window_id(60, generated // 1000 + 60)
            tx("Request", next_window, worker.SOURCE, fulfiller_addr, "30")
            next_job = worker.query(home)
            worker.fulfill(home, next_job["id"], [source_sha], str(generated), prompt_sha,
                           "fixture", "review", "review", 1,
                           json.dumps({"decision": "review",
                                       "reason": "USGS fixture evidence."}))
            next_done = worker.query(home)
            check("two-windows-two-jobs",
                  next_window != window and next_job["key"] == next_window
                  and next_job["id"] != window_job["id"]
                  and next_done["state"] == "fulfilled"
                  and next_done["requests"] == str(int(window_done["requests"]) + 1),
                  json.dumps({"first": window, "second": next_window,
                              "ids": [window_job["id"], next_job["id"]]}))

            now_ms = int(time.time() * 1000)
            both = worker.prepare([worker.SOURCE, worker.SOURCE_M25], [raw, m25_raw], now_ms)
            tx("Request", "both-feeds", worker.SOURCE + "," + worker.SOURCE_M25,
               fulfiller_addr, "30")
            both_job = worker.query(home)
            worker.fulfill(home, both_job["id"], both["source_sha256"], both["generated_ms"],
                           both["prompt_sha256"], "fixture", "review", "review", 2,
                           json.dumps({"decision": "review",
                                       "reason": "USGS fixture evidence.",
                                       "citations": [
                                           {"id": "S1", "quote": '"mag": 5.5'},
                                           {"id": "S2", "quote": '"mag": 5.6'}]}))
            both_done = worker.query(home)
            check("multi-source-job",
                  both_done["state"] == "fulfilled" and both_done["source_count"] == "2"
                  and both_done["source_sha256_1"] == both["source_sha256"][0]
                  and both_done["source_sha256_2"] == both["source_sha256"][1]
                  and both_done["citation_count"] == "2",
                  json.dumps({k: both_done[k] for k in
                              ("id", "state", "source_count", "citation_count")}))

            tx("Request", "bad-quote", worker.SOURCE, fulfiller_addr, "30")
            bad_state = worker.query(home)
            calls = []
            rejected = worker.relay(
                bad_state, [source_sha], prompt_sha, [raw], int(time.time() * 1000), "fixture",
                lambda prompt: {"outcome": "response", "model": worker.MODEL,
                                "content": json.dumps({
                                    "decision": "review",
                                    "reason": "USGS feed supports this.",
                                    "citations": [{"id": "S1", "quote": "magnitude 9.9"}]})},
                lambda *args: calls.append(args))
            check("citation-quote-rejected-on-chain",
                  rejected["outcome"] == "invalid_model_answer" and not calls
                  and worker.query(home) == bad_state,
                  "quote absent from the pinned snapshot; nothing was submitted")

            source_check = invoke(["sha256sum", str(worker.snapshot_path(source_sha))]).split()[0]
            prompt_check = invoke(["sha256sum", str(worker.EVIDENCE / ("prompt-" + prompt_sha + ".txt"))]).split()[0]
            check("snapshot-hash-matches-chain",
                  source_check == job1_after["source_sha256_1"] and prompt_check == job1_after["prompt_sha256"],
                  "independent sha256sum matches both chain digests")

            with urllib.request.urlopen("http://" + REMOTE + "/status", timeout=3) as response:
                final_network = json.load(response)["result"]["node_info"]["network"]
            check("chain-identity-stable", final_network == network, final_network)
        finally:
            node.terminate()
            try:
                node.wait(timeout=10)
            except subprocess.TimeoutExpired:
                node.kill()
                node.wait()

    passed = sum(ok for _, ok in results)
    print(f"CASES {passed}/{len(results)}", flush=True)
    if passed != len(results):
        raise RuntimeError("battery cases failed")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, worker.EvidenceError, subprocess.SubprocessError) as exc:
        print("FAILED:", exc, file=sys.stderr)
        raise SystemExit(1)
