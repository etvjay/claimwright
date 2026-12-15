#!/usr/bin/env python3
"""quotecheck.py — a citation quote must be text the pinned bytes actually contain.

Runs the shipped validate_answer against a one-source snapshot and prints what it decided for
each quote. A quote made only of whitespace normalises to the empty string, which is a
substring of every document, so this case is the one that tells real anchoring apart from a
substring test that cannot fail.

Exit 0 only if the two absent quotes are rejected and the present one is accepted.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import evidence_worker as worker  # noqa: E402

NOW = 1797276000000
RAW = json.dumps({
    "type": "FeatureCollection",
    "metadata": {"generated": NOW, "count": 1, "url": worker.SOURCE, "status": 200},
    "features": [{"properties": {"mag": 5.5, "time": NOW - 1000}}],
}).encode()

CASES = [("only whitespace", "     ", "invalid_model_answer"),
         ("spaced-out word", "u s g s", "invalid_model_answer"),
         ("absent text", "not in the pinned bytes", "invalid_model_answer"),
         ("present text", '"mag": 5.5', "response")]


def main():
    items = worker.evidence_items([worker.SOURCE], [RAW], NOW)
    failures = 0
    for label, quote, expected in CASES:
        response = {"outcome": "response", "model": worker.MODEL,
                    "content": json.dumps({"decision": "review",
                                           "reason": "The USGS feed shows it.",
                                           "citations": [{"id": "S1", "quote": quote}]})}
        outcome = worker.validate_answer(response, items).get("outcome")
        verdict = "ok" if outcome == expected else "WRONG"
        if outcome != expected:
            failures += 1
        print(f"{verdict}: quote=[{quote}] -> {outcome} (expected {expected})")
    print(f"quote anchoring: {len(CASES) - failures}/{len(CASES)} as the criteria require")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
