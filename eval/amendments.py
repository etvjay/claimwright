#!/usr/bin/env python3
"""amendments.py — a criteria clause amended after the code must be dated and say what changed.

The criteria documents are the promise; a clause quietly rewritten to match what shipped is how
a promise stops meaning anything. This reads every `*_CRITERIA.md`, finds each amendment and
requires a date and an explanation long enough to carry the shipped read. It prints each one, so
the list itself is the evidence rather than a claim that the documents are in order.
"""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
AMENDMENT = re.compile(r"Amended (\d{4}-\d{2}-\d{2}):(.*?)(?=Amended \d{4}-\d{2}-\d{2}:|\Z)",
                       re.S)
MINIMUM = 80


def main():
    documents = sorted(ROOT.glob("*_CRITERIA.md"))
    if not documents:
        print("no criteria documents found")
        return 1
    total = 0
    failed = 0
    for document in documents:
        text = " ".join(document.read_text().split())
        found = list(AMENDMENT.finditer(text))
        if not found:
            print(f"{document.name}: 0 amendments")
            continue
        for match in found:
            total += 1
            date, body = match.group(1), match.group(2).strip()
            if len(body) < MINIMUM:
                print(f"{document.name}: amendment dated {date} carries {len(body)} characters, "
                      f"fewer than the {MINIMUM} an explanation needs: {body!r}")
                failed += 1
                continue
            print(f"{document.name} {date}: {body[:110].strip()}…")
    print(f"amendments {total}, underspecified {failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
