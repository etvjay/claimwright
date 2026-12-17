#!/usr/bin/env python3
"""Sample worker for the agreement starter.

Reads one fixture, submits it as the named fulfiller, and reports what happened.
It holds no key of its own: it is handed a keybase and a test password file, and
it never prints either. Self-contained on purpose — it depends on `gnokey` and on
nothing in this repository.
"""

import argparse
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent


def gnokey(explicit):
    if explicit:
        return explicit
    home = os.environ.get("REALM_HOME")
    if home:
        release = "v1.9.0"
        capsule = HERE / "capsule.json"
        if capsule.exists():
            release = json.loads(capsule.read_text())["runtime"]["release"]
        candidate = pathlib.Path(home) / "toolchain" / ("gno-" + release) / "gnokey_linux_amd64"
        if candidate.exists():
            return str(candidate)
    found = shutil.which("gnokey")
    if found:
        return found
    raise SystemExit("gnokey not found: pass --gnokey or run `realm doctor --provision`")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--id", type=int, required=True, help="request id to fulfill")
    parser.add_argument("--fixture", default="fixtures/accept.json")
    parser.add_argument("--package", required=True)
    parser.add_argument("--keybase", required=True)
    parser.add_argument("--password-file", required=True)
    parser.add_argument("--account", default="worker")
    parser.add_argument("--remote", default="127.0.0.1:36658")
    parser.add_argument("--chain-id", default="realm-local")
    parser.add_argument("--gnokey")
    args = parser.parse_args()

    report = json.loads(pathlib.Path(args.fixture).read_text())
    for field, kind in (("observed", int), ("answer", str)):
        if not isinstance(report.get(field), kind):
            raise SystemExit(f"fixture is missing a {kind.__name__} {field!r}")
    if not 0 <= report["observed"] <= 1000000:
        raise SystemExit("observed is outside the schema range")
    if len(report["answer"]) > 512:
        raise SystemExit("answer is longer than the schema allows")

    password = pathlib.Path(args.password_file).read_text().strip()
    command = [gnokey(args.gnokey), "maketx", "call", "-home", args.keybase,
               "-insecure-password-stdin", "-pkgpath", args.package, "-func", "Fulfill",
               "-args", str(args.id), "-args", str(report["observed"]),
               "-args", report["answer"],
               "-gas-fee", "2000000ugnot", "-gas-wanted", "20000000",
               "-simulate", "skip", "-broadcast", "-chainid", args.chain_id,
               "-remote", args.remote, args.account]
    completed = subprocess.run(command, input=password + "\n", capture_output=True, text=True)
    output = (completed.stdout + completed.stderr).strip()
    if completed.returncode:
        print(json.dumps({"outcome": "refused", "id": args.id,
                          "error": output.splitlines()[-1] if output else "unknown"}))
        return 1
    height = re.search(r"HEIGHT:\s+(\d+)", output)
    print(json.dumps({"outcome": "submitted", "id": args.id,
                      "observed": report["observed"],
                      "height": int(height.group(1)) if height else None}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
