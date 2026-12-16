#!/usr/bin/env python3
"""Exercise a realm request and off-chain model relay on a disposable local chain."""

import argparse
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

import live_worker
from run_offline import KEY, NODE, PASSWORD, REMOTE, ROOT, SOURCE, invoke

PROMPT = "Reply with exactly: realm-ai-ready"
PACKAGE = live_worker.PACKAGE


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--fixture", action="store_true")
    group.add_argument("--live", action="store_true")
    args = parser.parse_args()
    mode = "--live" if args.live else "--fixture"
    with socket.socket() as sock:
        if sock.connect_ex(("127.0.0.1", 36657)) == 0:
            raise RuntimeError("localhost port 36657 is already in use")
    source = (SOURCE / "gno.land/pkg/integration/node_testing.go").read_text()
    seed = re.search(r'DefaultAccount_Seed\s*=\s*"([^"]+)"', source)
    if not seed:
        raise RuntimeError("upstream public test fixture not found")
    with tempfile.TemporaryDirectory(prefix="realm-live-test-") as home:
        invoke([KEY, "add", "-home", home, "-recover", "-nobackup",
                "-insecure-password-stdin", "devtest"],
               text_input=seed.group(1) + "\n" + PASSWORD + "\n" + PASSWORD + "\n")
        listing = invoke([KEY, "list", "-home", home])
        worker_match = re.search(r"devtest .*addr: (g1[a-z0-9]+)", listing)
        if not worker_match:
            raise RuntimeError("could not read the worker address")
        worker_addr = worker_match.group(1)
        env = os.environ.copy()
        env.update({"GNOROOT": str(SOURCE), "REALM_LAB_TEST_HOME": home})
        node = subprocess.Popen([
            NODE, "-root", str(SOURCE), "-home", home, "-no-watch", "-no-web",
            "-no-examples", "-unsafe-api=false", "-node-rpc-listener", REMOTE,
            "-chain-id", "realm-ai-local",
        ], cwd=ROOT / "live_gateway", env=env, stdout=subprocess.DEVNULL,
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
            while True:
                try:
                    initial = live_worker.query(home)
                    break
                except subprocess.CalledProcessError as exc:
                    if "package not found" not in (exc.stdout or "") + (exc.stderr or ""):
                        raise RuntimeError("realm query failed") from exc
                    if node.poll() is not None or time.monotonic() >= deadline:
                        raise RuntimeError("local realm did not become ready") from exc
                    time.sleep(0.1)
            print("initial state:", json.dumps(initial), flush=True)

            def tx(function, *params, expected=0):
                command = [KEY, "maketx", "call", "-home", home, "-insecure-password-stdin",
                           "-pkgpath", PACKAGE, "-func", function]
                for param in params:
                    command += ["-args", param]
                command += ["-gas-fee", "2000000ugnot", "-gas-wanted", "20000000",
                            "-simulate", "skip", "-broadcast", "-chainid", "realm-ai-local",
                            "-remote", REMOTE, "devtest"]
                output = invoke(command, text_input=PASSWORD + "\n", expected=expected)
                if not re.search(r"HEIGHT:\s+[1-9]\d*", output):
                    raise RuntimeError("transaction did not execute in a block: " + output)
                return output

            request_tx = tx("Request", PROMPT, worker_addr)
            print("request transaction:", request_tx.strip(), flush=True)
            pending = live_worker.query(home)
            print("pending state:", json.dumps(pending), flush=True)
            if pending["state"] != "pending" or pending["prompt"] != PROMPT or pending["id"] != "1":
                raise RuntimeError("pending realm state does not match the request")

            worker = subprocess.run([sys.executable, str(ROOT / "live_worker.py"), mode],
                                    capture_output=True, text=True, timeout=90, env=env)
            print("worker result:", worker.stdout.strip(), flush=True)
            if worker.returncode:
                raise RuntimeError("worker did not fulfill request: " + worker.stderr)
            result = json.loads(worker.stdout)
            if result.get("outcome") != "response" or result.get("request_id") != pending["id"]:
                raise RuntimeError("invalid worker response")
            fulfilled = live_worker.query(home)
            print("fulfilled state:", json.dumps(fulfilled), flush=True)
            if (fulfilled["state"] != "fulfilled" or fulfilled["id"] != pending["id"] or
                fulfilled["prompt"] != pending["prompt"] or fulfilled["accepted"] != "1" or
                fulfilled["model"] != result["model"] or
                bytes.fromhex(fulfilled["result_hex"]).decode() != result["content"]):
                raise RuntimeError("realm result does not match the worker response")
            duplicate = tx("Fulfill", pending["id"], result["model"], fulfilled["result_hex"], expected=1)
            if "request is not pending" not in duplicate:
                raise RuntimeError("duplicate failed for an unexpected reason")
            after = live_worker.query(home)
            if after != fulfilled:
                raise RuntimeError("duplicate changed realm state")
            print("duplicate rejected; state unchanged:", json.dumps(after), flush=True)
            with urllib.request.urlopen("http://" + REMOTE + "/status", timeout=3) as response:
                network_after = json.load(response)["result"]["node_info"]["network"]
            if network_after != network:
                raise RuntimeError("chain identity changed")
            print("final chain:", network_after, flush=True)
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
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        print("FAILED:", exc, file=sys.stderr)
        raise SystemExit(1)
