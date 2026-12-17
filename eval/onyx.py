#!/usr/bin/env python3
"""Check that the page and the committed record say the same thing about what is deployed.

The record is evidence, not a claim: every package path, block height and transaction hash here
came from a broadcast, and any of them can be looked up on the chain it names. This check keeps
the page honest offline — it cannot prove the chain still holds the package, and it says so.

Usage:
    python3 eval/onyx.py        # prints CHECK lines and ONYX n/4
"""

import json
import pathlib
import re

EVAL = pathlib.Path(__file__).resolve().parent
CHECKS = []


def check(name, ok, detail):
    CHECKS.append((name, ok, detail))
    print(f"CHECK {name} {'PASS' if ok else 'FAIL'}: {detail}")


def main():
    record = json.loads((EVAL / "deployments.json").read_text())
    page = (EVAL.parent / "docs" / "index.html").read_text()
    readme = (EVAL.parent / "README.md").read_text()

    transactions = record.get("transactions") or []
    complete = (len(transactions) == 3
                and all(t.get("height") and re.fullmatch(r"[A-Za-z0-9+/=]{40,}", str(t.get("hash", "")))
                        for t in transactions)
                and all(t.get("deployed") for t in transactions))
    check("record", complete,
          f"{record.get('chainid')} {record.get('package')} in "
          f"{len(transactions)} transactions: "
          + ", ".join(str(t.get("height")) for t in transactions))

    paths = [t["pkgpath"] for t in transactions]
    on_page = record["package"] in page and all(t["pkgpath"] in page for t in transactions)
    hashes = all(t["hash"].replace("+", "\\+") in page or t["hash"] in page for t in transactions)
    check("page", on_page and hashes,
          "the page names the package paths and every transaction hash" if on_page and hashes
          else "the page and the record disagree about what is deployed")

    stated = ("not deployed" not in page.lower().split("what this page does not claim")[-1][:400])
    check("caveat", stated,
          "the page no longer says it is undeployed" if stated
          else "the page still lists 'not deployed' beside a deployment record")

    check("readme", record["package"] in readme,
          "the README names the deployed package path" if record["package"] in readme
          else "the README does not mention the deployment")

    signer = next(iter(record.get("signer", {}).values()), "")
    jobs = record.get("jobs") or []
    strangers = [job for job in jobs if job.get("requester") and job["requester"] != signer]
    accepted = [job for job in strangers if job.get("state") == "accepted"]
    # Prefer the job whose close was also captured, so the line names a height a reader can check.
    accepted.sort(key=lambda job: (job.get("closed") or {}).get("height") is None)
    check("job", bool(accepted),
          f"job {accepted[0]['id']} was opened by {accepted[0]['requester']}, accepted at observed "
          f"{accepted[0]['observed']} and closed at height {accepted[0]['closed']['height']}"
          if accepted else "no job on chain was opened by an address other than the deployer's")

    refusals = [job for job in jobs if job.get("refused")]
    named = refusals and refusals[0]["refused"]["reason"] == "unauthorized fulfiller"
    on_page_too = all(job["requester"] in page for job in accepted)
    check("refusal", bool(named) and on_page_too,
          "an address that was not the named fulfiller was refused on chain with "
          f"\"{refusals[0]['refused']['reason']}\"" if named and on_page_too
          else "the refusal is missing from the record or from the page")

    passed = sum(1 for _, ok, _ in CHECKS if ok)
    print(f"ONYX {passed}/{len(CHECKS)}")
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
