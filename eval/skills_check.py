#!/usr/bin/env python3
"""skills_check.py — every command a skill tells someone to run must be a command the CLI has.

The four skills are the part of the toolkit a reader copies from. A skill that names a verb the
CLI does not implement is worse than no skill: it fails on the reader's first line, and nothing in
the unit suite notices, because the skills are prose. This reads the commands out of every
SKILL.md — backticked spans and lines inside fenced blocks, never running prose — and checks each
verb against `realm/cli.py`'s own subparsers.
"""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
BACKTICKED = re.compile(r"`(?:bin/)?realm ([a-z][a-z-]*(?: [a-z][a-z-]*)?)")
FENCE = re.compile(r"```[a-z]*\n(.*?)```", re.S)
PROMPT = re.compile(r"^\$?\s*(?:bin/)?realm ([a-z][a-z-]*(?: [a-z][a-z-]*)?)")


def commands():
    source = (ROOT / "realm" / "cli.py").read_text()
    return set(re.findall(r'add_parser\("([a-z-]+)"', source))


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
        found = sorted(invocations(skill.read_text()))
        if not found:
            print(f"{skill.parent.name}: names no command, nothing to check")
            continue
        for invocation in found:
            head = invocation.split()[0]
            checked += 1
            if head in known:
                print(f"{skill.parent.name}: realm {invocation} ok")
            else:
                print(f"{skill.parent.name}: realm {invocation} is not a command the CLI has")
                failed += 1
    if not checked:
        print("no skill names a command; the check read nothing")
        return 1
    print(f"skill commands {checked}, unsupported {failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
