"""A disposable local chain, its keys, and the two calls the toolkit makes against it.

Nothing here invents a client: `gnodev` runs the node, `gnokey` signs and queries,
and the toolkit only drives them. The chain lives in the project directory and is
torn down when the process ends.
"""

import collections
import json
import os
import re
import secrets
import socket
import signal
import subprocess
import threading
import time
import urllib.error
import urllib.request

from . import toolchain

CHAIN_ID = "realm-local"
RPC = "127.0.0.1:36658"
WEB = "127.0.0.1:8888"
TEST_PASSWORD_ENV = "REALM_TEST_PASSWORD"


class ChainError(Exception):
    pass


def bin_path(name):
    path = toolchain.root() / (name + "_linux_amd64")
    if not path.exists():
        raise ChainError(f"{name} is not provisioned; run: realm doctor --provision")
    return path


def gno(*args, cwd=None, check=True):
    completed = subprocess.run([str(bin_path("gno")), *args],
                               cwd=str(cwd) if cwd else None, env=toolchain.env(),
                               capture_output=True, text=True)
    if check and completed.returncode:
        raise ChainError(f"gno {' '.join(args)} failed: "
                         + (completed.stderr or completed.stdout).strip())
    return completed


def gnokey(*args, stdin=None, check=True):
    completed = subprocess.run([str(bin_path("gnokey")), *args], input=stdin,
                               capture_output=True, text=True, env=toolchain.env())
    if check and completed.returncode:
        raise ChainError("gnokey " + args[0] + " failed: "
                         + (completed.stderr or completed.stdout).strip())
    return completed


# --- keys ---------------------------------------------------------------------------------

def mnemonic():
    """A fresh 24-word seed. It is returned to the caller and never written or printed."""
    completed = gnokey("generate")
    words = completed.stdout.strip().split()
    if len(words) < 12:
        raise ChainError("gnokey generate returned no mnemonic")
    return " ".join(words)


def add_key(home, name, words, password):
    stdin = "\n".join([words, password, password]) + "\n"
    gnokey("add", "-home", str(home), "-recover", "-nobackup",
           "-insecure-password-stdin", name, stdin=stdin)


def addresses(home):
    """name -> address for every key in the keybase. No password needed to list."""
    completed = gnokey("list", "-home", str(home), check=False)
    found = {}
    for line in completed.stdout.splitlines():
        match = re.search(r"^\d+\.\s+(\S+).*addr:\s*(\S+)", line.strip())
        if match:
            found[match.group(1)] = match.group(2)
    return found


def new_password():
    return secrets.token_hex(16)


# gnodev prints the wallet mnemonic of the default dev account when it creates
# one. That account is the published test seed, not a private key, but a log that
# carries a mnemonic cannot be handed to anyone, so every captured line goes
# through here first.
_MNEMONIC_FIELD = re.compile(r'mnemonic="[^"]*"')
_MNEMONIC_LINE = re.compile(r"(?m)^(\s*)((?:[a-z]{3,8}\s+){11,23}[a-z]{3,8})\s*$")


def redact(text):
    text = _MNEMONIC_FIELD.sub('mnemonic="<redacted>"', text or "")
    return _MNEMONIC_LINE.sub(lambda m: m.group(1) + "<redacted>", text)


# --- node ---------------------------------------------------------------------------------

def _occupied(addr):
    """True when the port cannot be taken: a live listener, or a bind already held.

    Accepting connections is not the only way a port is taken. A process that has bound but
    not yet called listen refuses connections, so a connect test calls it free and gnodev then
    dies on the bind. Trying the bind ourselves is the stricter question, and it is the one
    gnodev will ask.
    """
    host, _, port = addr.rpartition(":")
    with socket.socket() as sock:
        # A backlog that is already full neither accepts nor refuses, so a blocking connect sits
        # in SYN retransmission for minutes. The wait itself must never become the hang.
        sock.settimeout(0.2)
        try:
            if sock.connect_ex((host, int(port))) == 0:
                return True
        except OSError:
            return True
    with socket.socket() as sock:
        try:
            sock.bind((host, int(port)))
        except OSError:
            return True
    return False


def await_free(addr, timeout=12.0):
    """Wait for the address to be released, and say whose port it is if it never is.

    A node stopped a moment ago keeps the listener for a few hundred milliseconds, and
    gnodev reports that as "unable to setup proxy: failed to listen", which reads like a
    configuration fault rather than the race it is. Two projects grading back to back hit
    it regularly, so the wait lives here rather than in every caller.
    """
    deadline = time.monotonic() + timeout
    while _occupied(addr):
        if time.monotonic() >= deadline:
            raise ChainError(f"{addr} is held by another process; stop it, or pass --rpc "
                             f"to grade on a different port")
        time.sleep(0.1)


class Node:
    """A `gnodev` process on the project directory. Start, wait for /status, stop.

    The node writes to a pipe that a reader thread drains, because the mnemonic of
    the default dev account comes out of that pipe and a log nobody reads would
    block the node on a full buffer instead.
    """

    def __init__(self, project_root, keybase, chain_id=CHAIN_ID, rpc=RPC, web=False,
                 web_listener=WEB, echo=False):
        self.project = str(project_root)
        self.keybase = str(keybase)
        self.chain_id = chain_id
        self.rpc = rpc
        self.web = web
        self.web_listener = web_listener
        self.echo = echo
        self.process = None
        self.lines = collections.deque(maxlen=400)
        self._reader = None

    def start(self):
        await_free(self.rpc)
        # No -root: gnodev takes the toolchain from $GNOROOT and the workspace from
        # the working directory; passing -root sends stdlib lookup to the wrong tree
        # and the node refuses to start with 'failed loading stdlib "errors"'.
        command = [str(bin_path("gnodev")), "local",
                   "-home", self.keybase,
                   "-no-watch", "-no-examples", "-unsafe-api=false",
                   "-node-rpc-listener", self.rpc,
                   "-chain-id", self.chain_id]
        if self.web:
            command += ["-web-listener", self.web_listener]
        else:
            command.insert(3, "-no-web")
        # Its own session: the node must die with this process, not keep a port
        # held after a Ctrl-C lands on the wrong process in the group.
        self.process = subprocess.Popen(command, cwd=self.project, env=toolchain.env(),
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        text=True, bufsize=1, start_new_session=True)
        self._reader = threading.Thread(target=self._drain, daemon=True)
        self._reader.start()
        return self

    def _drain(self):
        for line in self.process.stdout:
            clean = redact(line.rstrip("\n"))
            self.lines.append(clean)
            if self.echo and clean.strip():
                print(clean, flush=True)

    def tail(self, count=12):
        return "\n".join(list(self.lines)[-count:])

    def wait_ready(self, timeout=45):
        deadline = time.monotonic() + timeout
        while True:
            if self.process.poll() is not None:
                if self._reader:
                    self._reader.join(timeout=2)
                raise ChainError("the local node exited before it was ready:\n" + self.tail())
            try:
                network = self.network()
                if network == self.chain_id:
                    return self
                raise ChainError(f"the node on {self.rpc} reports chain {network!r}, "
                                 f"not {self.chain_id!r}")
            except (urllib.error.URLError, OSError, KeyError, json.JSONDecodeError):
                pass
            if time.monotonic() >= deadline:
                raise ChainError(f"the local node did not become ready within {timeout}s")
            time.sleep(0.1)

    def network(self):
        with urllib.request.urlopen("http://" + self.rpc + "/status", timeout=1) as response:
            return json.load(response)["result"]["node_info"]["network"]

    def stop(self):
        if not self.process or self.process.poll() is not None:
            return
        try:
            os.killpg(os.getpgid(self.process.pid), signal.SIGTERM)
        except (ProcessLookupError, PermissionError):
            self.process.terminate()
        try:
            self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(os.getpgid(self.process.pid), signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                self.process.kill()
            self.process.wait(timeout=5)

    def __enter__(self):
        return self.start()

    def __exit__(self, *_):
        self.stop()


# --- calls --------------------------------------------------------------------------------

def call(keybase, password, account, package, function, *args, expect_ok=True):
    command = ["maketx", "call", "-home", str(keybase), "-insecure-password-stdin",
               "-pkgpath", package, "-func", function]
    for argument in args:
        command += ["-args", str(argument)]
    command += ["-gas-fee", "2000000ugnot", "-gas-wanted", "20000000",
                "-simulate", "skip", "-broadcast", "-chainid", CHAIN_ID,
                "-remote", RPC, account]
    completed = gnokey(*command, stdin=password + "\n", check=False)
    ok = completed.returncode == 0
    if expect_ok and not ok:
        raise ChainError(f"{function} failed: "
                         + (completed.stderr or completed.stdout).strip()[-800:])
    height = re.search(r"HEIGHT:\s+(\d+)", completed.stdout + completed.stderr)
    return ok, (completed.stdout + completed.stderr).strip(), int(height.group(1)) if height else None


def send(keybase, password, account, to, amount="5000000000ugnot"):
    command = ["maketx", "send", "-home", str(keybase), "-insecure-password-stdin",
               "-to", to, "-send", amount, "-gas-fee", "2000000ugnot",
               "-gas-wanted", "20000000", "-simulate", "skip", "-broadcast",
               "-chainid", CHAIN_ID, "-remote", RPC, account]
    completed = gnokey(*command, stdin=password + "\n", check=False)
    if completed.returncode:
        raise ChainError("funding failed: " + (completed.stderr or completed.stdout).strip()[-800:])


def render(keybase, package, request_id=""):
    """The realm's own view, as key=value pairs. Raises when the package is not deployed."""
    completed = gnokey("query", "-home", str(keybase), "-remote", RPC,
                       "-data", package + ":" + str(request_id), "vm/qrender", check=False)
    text = completed.stdout + completed.stderr
    if "data: " not in text:
        raise ChainError("realm view unavailable: " + text.strip()[-400:])
    state = {}
    for line in text.split("data: ", 1)[1].splitlines():
        name, sep, value = line.partition("=")
        if not sep:
            continue
        if name in state:
            raise ChainError("realm view repeated the field " + name)
        state[name] = value
    return state


def faucet_seed():
    """The upstream public development account, read from the pinned source at runtime.

    It is a published test fixture, prefunded in the local genesis: it pays gas for
    the generated identities and never holds anything of value.
    """
    text = (toolchain.source() / "gno.land/pkg/integration/node_testing.go").read_text()
    match = re.search(r'DefaultAccount_Seed\s*=\s*"([^"]+)"', text)
    if not match:
        raise ChainError("the upstream development-account seed is not in the pinned source")
    return match.group(1)


def fund_test_identities(keybase, password, addresses_to_fund, faucet="faucet"):
    seed = faucet_seed()
    add_key(keybase, faucet, seed, password)
    for address in addresses_to_fund:
        send(keybase, password, faucet, address)


def describe():
    return {"chain_id": CHAIN_ID, "rpc": RPC, "web": WEB, "toolchain": str(toolchain.root()),
            "source": str(toolchain.source()), "release": toolchain.RELEASE,
            "source_commit": toolchain.SOURCE_COMMIT, "pid_owner": os.getpid()}
