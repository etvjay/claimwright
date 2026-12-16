#!/usr/bin/env python3
"""Test the rules eval/run.py claims, in the cases a passing run never reaches.

The runner is the instrument: every other criterion in this repository is a verdict it
handed down. So its own rules get a read too — a check that prints nothing cannot pass,
exit 3 is blocked rather than failed, a timeout kills what the check started, a failing
health gate voids the run instead of scoring it, an adjudication can move a blocked
criterion and cannot move a fail, and a malformed rubric is refused rather than graded.

No chain, no network, no Node. Each case is a throwaway directory under a temp dir.

Usage:
    python3 eval/runner_contract.py        # prints the cases, exits 1 if any disagrees
"""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time

EVAL = os.path.dirname(os.path.abspath(__file__))
RUNNER = os.path.join(EVAL, "run.py")
SHA = "a" * 64
ARTEFACT = ("commit: 2b39771ff736d04e34b5115982caa82aa06a5bab\n"
            f"artefact_sha256: {SHA}\n"
            "timestamp: 2026-12-16T15:00:00Z\n"
            "environment.python: " + sys.version.split()[0] + "\n")

failures = []


def record_case(name, ok, note):
    print(f"case {name:<14} {'PASS' if ok else 'FAIL'}  {note}")
    if not ok:
        failures.append(name)


def criterion(identifier, command, timeout_ms=None):
    check = {"kind": "sh", "run": command}
    if timeout_ms:
        check["timeoutMs"] = timeout_ms
    return {"id": identifier, "group": "work", "weight": 1,
            "statement": f"{identifier} is stated so a stranger could read it",
            "observe": f"{identifier} is observed from a read",
            "threshold": f"{identifier} passes when the read says so",
            "check": check}


def grade(directory, criteria, health=None, ledger=None, strict=False, groups=None):
    """Write the case, run the runner on it, and return (exit code, report)."""
    payload = {"product": "runner-contract", "groups": groups or {"work": {"weight": 100}},
               "criteria": criteria}
    if health:
        payload["health"] = health
    with open(os.path.join(directory, "criteria.json"), "w") as handle:
        json.dump(payload, handle)
    with open(os.path.join(directory, "artefact.txt"), "w") as handle:
        handle.write(ARTEFACT)
    if ledger is not None:
        with open(os.path.join(directory, "adjudications.json"), "w") as handle:
            json.dump({"entries": ledger}, handle)
    out = os.path.join(directory, "report.json")
    command = [sys.executable, RUNNER,
               "--criteria", os.path.join(directory, "criteria.json"),
               "--artefact", os.path.join(directory, "artefact.txt"),
               "--json", out, "--md", os.path.join(directory, "report.md")]
    completed = subprocess.run(command + (["--strict"] if strict else []),
                               capture_output=True, text=True, cwd=directory)
    if not os.path.exists(out):
        return completed.returncode, {}
    with open(out) as handle:
        return completed.returncode, json.load(handle)


def verdicts(report):
    return [(row["id"], row["verdict"]) for row in report.get("results", [])]


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def main():
    scratch = tempfile.mkdtemp(prefix="runner-contract-")

    def case(name):
        directory = os.path.join(scratch, name)
        os.makedirs(directory)
        return directory

    code, report = grade(case("silent"), [criterion("C1", "true")])
    report_verdict = verdicts(report)
    record_case("silent-pass", code == 1 and report_verdict == [("C1", "fail")],
           f"exit {code}, {report_verdict}, reason: {report['results'][0]['reason'][:44]}")

    code, report = grade(case("exit3"), [criterion("C1", 'echo "no chain here"; exit 3')])
    loose_ok = code == 0 and verdicts(report) == [("C1", "blocked")]
    strict_code, strict_report = grade(case("exit3-strict"),
                                       [criterion("C1", 'echo "no chain here"; exit 3')], strict=True)
    record_case("exit-3", loose_ok and strict_code == 1 and verdicts(strict_report) == [("C1", "blocked")],
           f"loose exit {code}, strict exit {strict_code}, verdict {verdicts(report)[0][1]}")

    port = free_port()
    directory = case("timeout")
    code, report = grade(directory, [criterion(
        "C1", f"sh -c 'python3 -m http.server {port} >/dev/null 2>&1 & sleep 10'", timeout_ms=700)])
    time.sleep(0.2)
    with socket.socket() as probe:
        listening = probe.connect_ex(("127.0.0.1", port)) == 0
    record_case("timeout", verdicts(report) == [("C1", "blocked")] and not listening,
           f"verdict {verdicts(report)[0][1]}, child still holding port {port}: {listening}")

    code, report = grade(case("health"), [criterion("C1", "echo fine")],
                         health={"run": "echo 'python 3.11 missing'; exit 1"})
    record_case("health-gate", code == 3 and report["void"] and not report["results"]
           and report["voidReason"].startswith("health gate failed"),
           f"exit {code}, void {report['void']}, reason: {report['voidReason'][:52]}")

    moved = {"C1": {"verdict": "pass", "by": "owner",
                    "reason": "no chain on this host; the vector was checked by hand",
                    "read": "vector 4F1B matched the published digest"}}
    code, report = grade(case("adjudicated"), [criterion("C1", 'echo "no chain"; exit 3'),
                                               criterion("C2", 'echo wrong; exit 1')], ledger=moved)
    applied = [entry["id"] for entry in report["adjudications"]["applied"]]
    code2, report2 = grade(case("refused"), [criterion("C1", 'echo wrong; exit 1')], ledger=moved)
    refused = report2["adjudications"]["refused"]
    record_case("adjudication",
           applied == ["C1"] and verdicts(report) == [("C1", "pass"), ("C2", "fail")]
           and code2 == 1 and verdicts(report2) == [("C1", "fail")] and len(refused) == 1,
           f"blocked -> pass applied {applied}; fail refused: {refused[0]['why'][:46]}")

    bad_weights = grade(case("bad-weights"), [criterion("C1", "true")],
                        groups={"work": {"weight": 90}})[0]
    bad_check = grade(case("bad-check"), [{"id": "C1", "group": "work", "weight": 1,
                                          "statement": "s", "observe": "o", "threshold": "t",
                                          "check": {"kind": "module", "module": "x.py"}}])[0]
    missing_artefact = subprocess.run(
        [sys.executable, RUNNER, "--criteria", os.path.join(scratch, "bad-weights", "criteria.json"),
         "--artefact", os.path.join(scratch, "no-such-file.txt"),
         "--json", os.path.join(scratch, "void.json")], capture_output=True, text=True).returncode
    record_case("config", bad_weights == 2 and bad_check == 2 and missing_artefact == 2,
           f"weights summing to 90: exit {bad_weights}; module check: exit {bad_check}; "
           f"missing artefact: exit {missing_artefact}")

    total = 7
    print(f"RUNNER {total - len(failures)}/{total}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
