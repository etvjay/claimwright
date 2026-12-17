#!/usr/bin/env python3
"""Run `gno test` in every shipped realm package and print one verdict per package.

`verify.py` records this as the single `realm-test` gate, so adding a package
does not change the gate count a reader has already been given.
"""

import os
import pathlib
import subprocess
import sys

import setup

ROOT = pathlib.Path(__file__).resolve().parent
TOOLS = setup.TOOLS  # one resolver, in setup.py: the toolchain lives outside the repository
GNO = TOOLS / "gno_linux_amd64"
SOURCE = TOOLS / "gno-src"
PACKAGES = ("compose", "evidence_gateway", "gateway", "live_gateway", "inference",
            "phase0_crossing", "finance_ledger", "libs/approvals", "libs/disputes",
            "libs/evidence", "libs/grants", "libs/schedule", "realm/jobs")


def main():
    env = {**os.environ, "GNOROOT": str(SOURCE)}
    failed = []
    for package in PACKAGES:
        directory = ROOT / package
        if not any(directory.glob("*_test.gno")):
            print(f"PKG {package} SKIP (no tests)")
            continue
        completed = subprocess.run([str(GNO), "test", "-root-dir", str(SOURCE), "."],
                                   cwd=str(directory), env=env,
                                   capture_output=True, text=True)
        ok = completed.returncode == 0
        print(f"PKG {package} {'PASS' if ok else 'FAIL'}")
        if not ok:
            failed.append(package)
            print((completed.stdout + completed.stderr).strip()[-2000:], file=sys.stderr)
    print(f"PACKAGES {len(PACKAGES) - len(failed)}/{len(PACKAGES)}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
