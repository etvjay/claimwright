#!/usr/bin/env python3
"""Run the synthetic VM and local-chain fixture checks, without a provider key."""

import json
import os
import pathlib
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
import setup  # noqa: E402  (same directory)

TOOLS = setup.TOOLS
SOURCE = TOOLS / "gno-src"
GNO = str(TOOLS / "gno_linux_amd64")
KEY = str(TOOLS / "gnokey_linux_amd64")
NODE = str(TOOLS / "gnodev_linux_amd64")
PACKAGE = "gno.land/r/realm-ai-lab/gateway"
REMOTE = "127.0.0.1:36657"
PASSWORD = "realm-lab-test-only"


def invoke(args, *, cwd=None, text_input=None, env=None, expected=0):
    result = subprocess.run(args, cwd=cwd, input=text_input, env=env,
                            text=True, capture_output=True, timeout=60)
    output = result.stdout + result.stderr
    if result.returncode != expected:
        raise RuntimeError(f"command exit {result.returncode}, expected {expected}:\n{output}")
    return output


def main():
    vm = invoke([GNO, "test", "-root-dir", str(SOURCE), "-v",
                 "-print-runtime-metrics", "."], cwd=ROOT / "inference")
    for expected in ("zero score=-262144 class=false",
                     "positive score=786432 class=true",
                     "threshold score=0 class=true",
                     "negative weight score=-786432 class=false",
                     "--- PASS: TestRejectOutOfRange"):
        if expected not in vm:
            raise RuntimeError("missing VM result: " + expected)
    print(vm.strip(), flush=True)

    with socket.socket() as sock:
        if sock.connect_ex(("127.0.0.1", 36657)) == 0:
            raise RuntimeError("localhost port 36657 is already in use")

    source = (SOURCE / "gno.land/pkg/integration/node_testing.go").read_text()
    seed = re.search(r'DefaultAccount_Seed\s*=\s*"([^"]+)"', source)
    if seed is None:
        raise RuntimeError("upstream public test fixture not found")

    with tempfile.TemporaryDirectory(prefix="realm-lab-test-") as home:
        # This is the publicly documented upstream development account, never a real wallet.
        invoke([KEY, "add", "-home", home, "-recover", "-nobackup",
                "-insecure-password-stdin", "devtest"],
               text_input=seed.group(1) + "\n" + PASSWORD + "\n" + PASSWORD + "\n")
        listing = invoke([KEY, "list", "-home", home])
        worker_match = re.search(r"devtest .*addr: (g1[a-z0-9]+)", listing)
        if not worker_match:
            raise RuntimeError("could not read the worker address")
        worker_addr = worker_match.group(1)
        env = os.environ.copy()
        env["GNOROOT"] = str(SOURCE)
        env["REALM_LAB_TEST_HOME"] = home
        node = subprocess.Popen([
            NODE, "-root", str(SOURCE), "-home", home, "-no-watch", "-no-web",
            "-no-examples", "-unsafe-api=false", "-node-rpc-listener", REMOTE,
            "-chain-id", "realm-ai-local",
        ], cwd=ROOT / "gateway", env=env, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL)
        try:
            deadline = time.monotonic() + 30
            while True:
                if node.poll() is not None:
                    raise RuntimeError("local node exited before readiness")
                try:
                    with urllib.request.urlopen("http://" + REMOTE + "/status", timeout=1) as response:
                        network = json.load(response)["result"]["node_info"]["network"]
                    if network != "realm-ai-local":
                        raise RuntimeError("unexpected local chain identity")
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise RuntimeError("local node did not become ready")
                    time.sleep(0.1)
            print("chain:", network, flush=True)

            def query():
                out = invoke([KEY, "query", "-home", home, "-remote", REMOTE,
                              "-data", PACKAGE + ":", "vm/qrender"])
                match = re.search(r"data: (.*)", out)
                if not match:
                    raise RuntimeError("missing realm state: " + out)
                return match.group(1)

            while True:
                probe = subprocess.run(
                    [KEY, "query", "-home", home, "-remote", REMOTE,
                     "-data", PACKAGE + ":", "vm/qrender"],
                    text=True, capture_output=True, timeout=5,
                )
                if probe.returncode == 0:
                    break
                if "package not found" not in probe.stdout + probe.stderr:
                    raise RuntimeError("realm readiness query failed: " + probe.stdout + probe.stderr)
                if node.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError("local realm did not become ready")
                time.sleep(0.1)

            def tx(function, *args, expected=0):
                command = [KEY, "maketx", "call", "-home", home,
                           "-insecure-password-stdin", "-pkgpath", PACKAGE,
                           "-func", function]
                for arg in args:
                    command += ["-args", arg]
                command += ["-gas-fee", "2000000ugnot", "-gas-wanted", "20000000",
                            "-simulate", "skip", "-broadcast", "-chainid",
                            "realm-ai-local", "-remote", REMOTE, "devtest"]
                out = invoke(command, text_input=PASSWORD + "\n", expected=expected)
                if not re.search(r"HEIGHT:\s+[1-9]\d*", out):
                    raise RuntimeError("transaction did not execute in a block: " + out)
                return out

            def expect_state(want):
                got = query()
                print("state:", got, flush=True)
                if got != want:
                    raise RuntimeError("expected state: " + want)

            expect_state("id=0 state= result= accepted=0")
            print(tx("Request", worker_addr).strip(), flush=True)
            pending = "id=1 state=pending result= accepted=0"
            expect_state(pending)
            rejected = tx("Fulfill", "2", "fixture-ai-and-data", expected=1)
            if "wrong request" not in rejected:
                raise RuntimeError("wrong request failed for an unexpected reason: " + rejected)
            print("wrong request: rejected in block", flush=True)
            expect_state(pending)
            print(invoke([sys.executable, str(ROOT / "fixture_worker.py")], env=env).strip(),
                  flush=True)
            fulfilled = "id=1 state=fulfilled result=fixture-ai-and-data accepted=1"
            expect_state(fulfilled)
            duplicate = tx("Fulfill", "1", "fixture-ai-and-data", expected=1)
            if "request is not pending" not in duplicate:
                raise RuntimeError("duplicate failed for an unexpected reason: " + duplicate)
            print("duplicate: rejected in block", flush=True)
            expect_state(fulfilled)
            print("No live provider or timeout test was performed. The "
                  "unauthorized-fulfiller path is covered by `gno test` in gateway/ "
                  "and not on this chain.")
        finally:
            node.terminate()
            try:
                node.wait(timeout=10)
            except subprocess.TimeoutExpired:
                node.kill()
                node.wait()


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print("FAILED:", exc, file=sys.stderr)
        raise SystemExit(1)
