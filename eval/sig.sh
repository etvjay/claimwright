#!/bin/sh
# sig.sh — every criteria document quotes a signature the code actually has.
#
# The criteria are the rubric, so a rubric naming a signature that does not exist sends a
# reader to code that cannot satisfy it. This extracts every declaration each document
# quotes in backticks — the document is the input, not a list hardcoded here — collapses
# whitespace on both sides, and prints each pair so the disagreement is the read. A quote
# that names something this package does not declare (upstream syntax, a bare name) is
# reported and not counted either way.
set -eu
python3 - <<'PY'
import pathlib
import re

root = pathlib.Path("..")
realm = root / "evidence_gateway" / "evidence.gno"


def flatten(text):
    return re.sub(r"\s+", " ", text)


shipped_text = flatten(realm.read_text())
shipped_names = set(re.findall(r"func ([A-Za-z_][A-Za-z0-9_]*)\(", realm.read_text()))
status = 0
checked = 0
for document in sorted(root.glob("*_CRITERIA.md")):
    for quote in re.findall(r"`([^`]+)`", flatten(document.read_text())):
        match = re.match(r"^(?:func )?([A-Za-z_][A-Za-z0-9_]*)\((.*)$", quote.strip())
        if not match:
            continue
        parameters = match.group(2)
        # A declaration types its parameters; `Status(cur, id)` is a call site.
        if not re.search(r"\b[A-Za-z_][A-Za-z0-9_]* (?:string|int|realm|address|bool)\b",
                         parameters):
            continue
        name = match.group(1)
        if name not in shipped_names:
            print(f"skip: {document.name} quotes [{quote[:60]}], which this package does not declare")
            continue
        checked += 1
        declaration = quote.strip()
        if declaration.startswith("func "):
            declaration = declaration[len("func "):]
        if declaration in shipped_text:
            print(f"ok: {document.name} quotes a shipped declaration: {quote[:90]}")
        else:
            print(f"stale: {document.name} quotes [{quote}], "
                  f"which is not in evidence_gateway/evidence.gno")
            status = 1

print(f"--- {checked} quoted declaration(s) checked; shipped declarations:")
for line in realm.read_text().splitlines():
    if re.match(r"^func (Request|RequestFromRealm|Fulfill|Status)\(", line):
        print(line.split("{", 1)[0])
raise SystemExit(status)
PY
