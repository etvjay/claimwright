#!/usr/bin/env python3
"""Chain assertions for this project: one acceptance, one rejection.

`realm test` runs this file as the last step and records its cases. It starts a
disposable `gnodev` on this directory, uses the project's isolated keybase, and
tears the node down afterwards.
"""

import json
import pathlib
import subprocess
import sys
import time

from realm import chain, project  # provided by the `realm` toolkit

ROOT = pathlib.Path(__file__).resolve().parent.parent


def main():
    manifest = project.load(ROOT)
    package = manifest["package"]
    keybase = project.keybase(ROOT)
    password = project.password(ROOT)
    people = manifest["identities"]
    cases = []

    def check(name, condition, read):
        cases.append(bool(condition))
        print(("CASE " + name + " PASS: " if condition else "CASE " + name + " FAIL: ") + read,
              flush=True)

    with chain.Node(ROOT, keybase, web=False) as node:
        node.wait_ready()
        deadline = time.monotonic() + 30
        while True:
            try:
                chain.render(keybase, package)
                break
            except chain.ChainError as error:
                if "not found" not in str(error) and "package" not in str(error).lower():
                    raise
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.2)

        # every identity that sends a transaction needs a funded account first:
        # an unfunded one fails CheckTx with "account does not exist" and the realm
        # never runs, which would look like a rejection that never happened
        chain.fund_test_identities(keybase, password,
                                   [people["requester"], people["worker"], people["outsider"]])
        ok, output, _ = chain.call(keybase, password, "requester", package, "Request",
                                   manifest["window_key"], people["worker"], 30)
        check("request-opened", ok, "requester opened a job naming the worker")

        report = subprocess.run(
            [sys.executable, str(ROOT / "worker.py"), "--id", "1",
             "--fixture", str(ROOT / "fixtures" / "accept.json"),
             "--package", package, "--keybase", str(keybase),
             "--password-file", str(ROOT / project.PASSWORD)],
            capture_output=True, text=True)
        submitted = json.loads(report.stdout or "{}")
        accepted = chain.render(keybase, package, "1")
        check("acceptance",
              report.returncode == 0 and submitted.get("outcome") == "submitted"
              and accepted.get("state") == "accepted" and accepted.get("observed") == "__ACCEPT_OBSERVED__",
              json.dumps({"worker": submitted.get("outcome"), "state": accepted.get("state"),
                          "observed": accepted.get("observed")}))

        ok, output, _ = chain.call(keybase, password, "requester", package, "Request",
                                   manifest["window_key"] + "-2", people["worker"], 30)
        before = chain.render(keybase, package, "2")
        refused, text, _ = chain.call(keybase, password, "outsider", package, "Fulfill",
                                      "2", "1", "reported by the wrong key", expect_ok=False)
        after = chain.render(keybase, package, "2")
        named = "unauthorized fulfiller" in text
        check("rejection",
              ok and not refused and named
              and after == before and after.get("state") == "pending",
              json.dumps({"refused": named,
                          "reason": "unauthorized fulfiller" if named else "refusal not named",
                          "state": after.get("state")}))

    passed = sum(cases)
    print(f"CASES {passed}/{len(cases)}")
    return 0 if passed == len(cases) else 1


if __name__ == "__main__":
    raise SystemExit(main())
