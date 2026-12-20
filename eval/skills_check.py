#!/usr/bin/env python3
"""skills_check.py — every command a skill tells someone to run must be a command the CLI has.

Read commands from SKILL.md and its reference directory, in backticked spans and lines inside
fenced blocks. Check each invocation's first verb against the registrations in realm/cli.py.
"""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CLI = r"(?:(?:bin/)?realm|npx --no -- claimwright)"
VERB = r"([a-z][a-z-]*(?: [a-z][a-z-]*)?)"
BACKTICKED = re.compile(r"`" + CLI + " " + VERB)
FENCE = re.compile(r"```[a-z]*\n(.*?)```", re.S)
PROMPT = re.compile(r"^\$?\s*(?:REALM_HOME=\S+ )?" + CLI + " " + VERB)


def commands():
    source = (ROOT / "realm" / "cli.py").read_text()
    return set(re.findall(r'\bcommands\.add_parser\(\s*"([a-z-]+)"', source))


def invocations(text):
    found = set(BACKTICKED.findall(text))
    for block in FENCE.finditer(text):
        for line in block.group(1).splitlines():
            match = PROMPT.match(line.strip())
            if match:
                found.add(match.group(1))
    return found


def main():
    known = commands()
    if not known:
        print("no subcommands found in realm/cli.py")
        return 1
    print("cli commands: " + ", ".join(sorted(known)))
    skills = sorted((ROOT / "skills").glob("*/SKILL.md"))
    if not skills:
        print("no skills found under skills/")
        return 1
    checked = 0
    failed = 0
    for skill in skills:
        docs = [skill, *sorted(skill.parent.glob("references/*.md"))]
        found = sorted(set().union(*(invocations(doc.read_text()) for doc in docs)))
        if not found:
            print(f"{skill.parent.name}: names no command, nothing to check")
            continue
        for invocation in found:
            head = invocation.split()[0]
            checked += 1
            if head in known:
                print(f"{skill.parent.name}: {invocation} ok")
            else:
                print(f"{skill.parent.name}: {invocation} is not a command the CLI has")
                failed += 1
    if not checked:
        print("no skill names a command; the check read nothing")
        return 1
    print(f"skill commands {checked}, unsupported {failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
