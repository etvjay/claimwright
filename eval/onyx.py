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


def job_on_page(job, page):
    """Every step the record carries is also named by the page, so the page cannot summarise a run
    the record does not have."""
    return all(str(step.get("height")) in page for step in (job.get("steps") or []))


def main():
    record = json.loads((EVAL / "deployments.json").read_text())
    # proof.html is the page that carries the deployment claims; the toolkit homepage became a
    # guide and links to the chain's own view instead, so it names no heights or hashes.
    page = (EVAL.parent / "docs" / "proof.html").read_text()
    readme = (EVAL.parent / "README.md").read_text()

    transactions = record.get("transactions") or []
    libraries = record.get("libraries") or []
    complete = (bool(transactions)
                and all(t.get("height") and re.fullmatch(r"[A-Za-z0-9+/=]{40,}", str(t.get("hash", "")))
                        for t in transactions)
                and all(t.get("deployed") for t in transactions)
                # A library whose height was not captured is acceptable only with the reason written
                # beside it; the record says null rather than a number it does not have.
                and all(lib.get("height") or (lib.get("note") or "").strip() for lib in libraries))
    check("record", complete,
          f"{record.get('chainid')} {record.get('package')} in "
          f"{len(transactions)} transactions: "
          + ", ".join(str(t.get("height")) for t in transactions)
          + f", with {len(libraries)} libraries referenced")

    on_page = (record["package"] in page
               and all(t["pkgpath"] in page for t in transactions)
               and all(lib["pkgpath"] in page for lib in libraries))
    hashes = all(t["hash"].replace("+", "\\+") in page or t["hash"] in page for t in transactions)
    check("page", on_page and hashes,
          "the page names the package, the libraries and every transaction hash" if on_page and hashes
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
    # The job this instance has run: six steps, every one with a height and a hash, and more than one
    # key acting. A single-key job would not show that delegation means anything.
    acting = [{step.get("by")} for job in jobs for step in (job.get("steps") or [])]
    keys = set().union(*acting) if acting else set()
    steps_ok = [job for job in jobs
                if len(job.get("steps") or []) == 6
                and all(step.get("height") and step.get("hash") for step in job["steps"])
                and job.get("state") == "accepted"
                and job.get("report", "").startswith("executed")
                and job.get("contest", "").startswith("resolved")]
    check("job", bool(steps_ok) and len(keys) >= 3 and job_on_page(steps_ok[0], page) if steps_ok else False,
          (f"job {steps_ok[0]['id']} ran six transactions from {len(keys)} keys: the delegate reported, "
           f"the countersignature decided, the contest closed as "
           f"'{steps_ok[0]['contest'].split(' ', 1)[-1]}'")
          if steps_ok else "no job on chain shows all three authorities running")

    refusals = [job for job in ((record.get("previous") or {}).get("jobs") or []) if job.get("refused")]
    named = refusals and refusals[0]["refused"]["reason"] == "unauthorized fulfiller"
    on_page_too = refusals and refusals[0]["requester"] in page
    check("refusal", bool(named) and on_page_too,
          "an address that was not the named fulfiller was refused on chain with "
          f"\"{refusals[0]['refused']['reason']}\"" if named and on_page_too
          else "the refusal is missing from the record or from the page")

    passed = sum(1 for _, ok, _ in CHECKS if ok)
    print(f"ONYX {passed}/{len(CHECKS)}")
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
