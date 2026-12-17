#!/usr/bin/env python3
"""Every package the eval runs must be in the repository, not only in the working tree.

This check exists because one was not: `libs/evidence` passed `gno test` locally and was absent from a
clone, because `.gitignore` carried `evidence/` for the collected payload snapshots and the rule also
matched the library. Nothing in the read said so — the package level PASS came from the working tree.
A check that asks git, rather than the filesystem, is the only one that would have noticed.
"""

import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from gno_tests import PACKAGES  # the one list of packages the realm-test gate runs

ROOT = pathlib.Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / "realm" / "templates"


def tracked(directory):
    listed = subprocess.run(["git", "ls-files", "--", str(directory)], cwd=str(ROOT),
                            capture_output=True, text=True)
    return {line for line in listed.stdout.splitlines() if line.strip()}


def main():
    missing = []
    for package in PACKAGES:
        listed = subprocess.run(["git", "ls-files", "--", package], cwd=str(ROOT),
                                capture_output=True, text=True)
        files = [line for line in listed.stdout.splitlines() if line.strip()]
        if listed.returncode != 0 or not files:
            missing.append(package)
    for package in missing:
        print(f"UNTRACKED {package}: gno test reads it, git does not carry it")
    print(f"TRACKED {len(PACKAGES) - len(missing)}/{len(PACKAGES)}")
    # The scaffolder ships whatever is in the template directory, so a file there that git does not
    # carry is a file no clone has — and the gate that scaffolds from a clone is where that shows up.
    carried = tracked("realm/templates")
    shipped, absent = 0, []
    for path in sorted(TEMPLATES.rglob("*")):
        if not path.is_file():
            continue
        shipped += 1
        if str(path.relative_to(ROOT)) not in carried:
            absent.append(str(path.relative_to(ROOT)))
    for path in absent:
        print(f"UNTRACKED {path}: the scaffolder copies it, git does not carry it")
    print(f"TEMPLATES {shipped - len(absent)}/{shipped}")
    return 1 if missing or absent else 0


if __name__ == "__main__":
    raise SystemExit(main())
