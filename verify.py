#!/usr/bin/env python3
"""Run every lab gate from a clean checkout and print one summary."""

import os
import pathlib
import subprocess
import sys

import setup

ROOT = pathlib.Path(__file__).resolve().parent
TOOLS = setup.TOOLS
GNO = TOOLS / "gno_linux_amd64"
SOURCE = TOOLS / "gno-src"
ENV = {**os.environ, "GNOROOT": str(SOURCE)}

GATES = [
    ("python-unit",
     [sys.executable, "-m", "unittest", "test_evidence_worker", "test_live_worker",
      "test_openrouter_probe", "test_scheduler"], ROOT),
    ("realm-test", [str(GNO), "test", "-root-dir", str(SOURCE), "."], ROOT / "evidence_gateway"),
    ("realm-lint", [str(GNO), "lint", "-root-dir", str(SOURCE), "."], ROOT / "evidence_gateway"),
    ("offline-fixture", [sys.executable, "run_offline.py"], ROOT),
    ("live-chain-fixture", [sys.executable, "run_live_chain.py", "--fixture"], ROOT),
    ("evidence-battery", [sys.executable, "run_evidence.py", "--fixture"], ROOT),
]


def main():
    ready = subprocess.run([sys.executable, str(ROOT / "setup.py"), "--check"])
    if ready.returncode:
        print("toolchain is not provisioned; run `python3 setup.py` first", file=sys.stderr)
        return 1
    results = []
    for name, command, cwd in GATES:
        print(f"\n== {name}", flush=True)
        completed = subprocess.run(command, cwd=str(cwd), env=ENV)
        results.append((name, completed.returncode == 0))
    print()
    for name, ok in results:
        print(f"GATE {name} {'PASS' if ok else 'FAIL'}")
    passed = sum(ok for _, ok in results)
    print(f"GATES {passed}/{len(results)}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
