#!/usr/bin/env python3
"""Local-only fixture relay. This does not call an AI or data provider."""

import pathlib
import os
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
import setup  # noqa: E402  (same directory)

KEY = str(setup.TOOLS / "gnokey_linux_amd64")
HOME = os.environ.get("REALM_LAB_TEST_HOME",
                      str(setup.TOOLS.parent / "devhome"))  # beside the toolchain, never in the repository
REMOTE = "127.0.0.1:36657"
PACKAGE = "gno.land/r/realm-ai-lab/gateway"


def run(args, *, signed=False):
    return subprocess.run(
        [KEY, *args],
        input="realm-lab-test-only\n" if signed else None,
        text=True,
        capture_output=True,
        check=True,
    ).stdout


def main():
    state = run(["query", "-home", HOME, "-remote", REMOTE, "-data", PACKAGE + ":", "vm/qrender"])
    match = re.search(r"data: id=(\d+) state=pending result= accepted=\d+", state)
    if not match:
        raise SystemExit("No pending fixture request")
    print("Fixture only: no AI or external data provider is called.")
    print(state.strip())
    print(run([
        "maketx", "call", "-home", HOME, "-insecure-password-stdin",
        "-pkgpath", PACKAGE, "-func", "Fulfill",
        "-args", match.group(1), "-args", "fixture-ai-and-data",
        "-gas-fee", "2000000ugnot", "-gas-wanted", "20000000",
        "-simulate", "skip", "-broadcast", "-chainid", "realm-ai-local",
        "-remote", REMOTE, "devtest",
    ], signed=True).strip())


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.stderr.write(exc.stderr or exc.stdout or "fixture worker failed\n")
        raise SystemExit(exc.returncode)
