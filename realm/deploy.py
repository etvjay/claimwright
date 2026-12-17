"""Publish a project's packages to a chain that already exists.

The agreement pattern deploys as the libraries its realm imports, then the realm itself. Each is
one `addpkg` transaction, signed by the project's own keybase — the one `realm init` made. This
module never creates, reads or prints a key, and it holds no funds: a network is a chain id, an RPC
URL and a faucet URL, nothing more.

Which libraries is not a list here: it is the `use (...)` block in the project's own `gnowork.toml`.
A second list in this file would drift the moment the template gained a library, and the failure
would look like a missing package on chain rather than a stale default.

Two rules keep a mistaken flag cheap. Without `--broadcast` nothing is signed: the plan,
its byte count and its price are printed and the command lines are there to read. And a
path under a named namespace is refused unless the name is the signer's own address,
because on gno.land a named namespace must be registered before anyone can deploy into it,
which is a decision for the owner rather than a step in a script.

Prices come from the chain's own rate card: gas at one ugnot per thousand gas units, and a
storage deposit of one hundred ugnot per byte the package adds. The estimate here is an
estimate — the receipt after a broadcast is the number that counts.
"""

import json
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import time

from . import chain, project

NETWORKS = {
    "dev": {
        "chainid": chain.CHAIN_ID,
        "remote": chain.RPC,
        "faucet": None,
        "note": "the local dev node; its genesis funds every key in the project keybase",
    },
    "onyx": {
        "chainid": "onyx-1",
        "remote": "https://rpc.onyx.testnets.gno.land:443",
        "faucet": "https://faucet.gno.land/",
        "note": "the current testnet, running mainnet's code with a faucet",
    },
    "mainnet": {
        "chainid": "gnoland-1",
        "remote": "https://rpc.gno.land:443",
        "faucet": None,
        "note": "production: no faucet, so the signer must already hold GNOT",
    },
}

# What the scaffolded realm imports, as the template writes it. A deploy rewrites the prefix
# to the deploying account's own namespace so the imports resolve to the packages published
# beside the realm instead of to a path only this repository's working copy has.
TEMPLATE_PREFIX = "gno.land/p/realm-ai-lab/"
# The chain's floor is one ugnot per thousand gas. The wanted figure is set above what the largest
# package this pattern ships simulates at: the realm, at 17 KB with the delegation, countersignature
# and contest states, used 28.7M in the rehearsal that found the old 20M was short. The fee is
# derived from the figure rather than typed beside it, so raising one cannot silently underpay.
GAS_WANTED = 40000000
STORAGE_UGNOT_PER_BYTE = 100


def gas_fee(gas_wanted=GAS_WANTED):
    floor = gas_wanted // 1000
    return floor + floor // 4


class DeployError(Exception):
    pass


def network(name):
    try:
        return NETWORKS[name]
    except KeyError:
        raise DeployError(f"unknown network {name!r}; known: {', '.join(sorted(NETWORKS))}") from None


def gno_files(directory):
    """The files that go on chain: source and the module file, never tests or fixtures.

    A `_test.gno` file carries assertions about this repository's fixtures, which a chain
    does not have; uploading them would spend a storage deposit on files that cannot run.
    """
    return sorted(path for path in directory.glob("*.gno") if not path.name.endswith("_test.gno"))


def rewrite(text, prefix, namespace):
    return text.replace(prefix, "gno.land/p/" + namespace + "/")


def declared_libraries(root):
    """The libraries a scaffolded project's workspace names, in the order it names them."""
    path = pathlib.Path(root) / "gnowork.toml"
    if not path.exists():
        raise DeployError(f"{path} does not exist; the project names its libraries there")
    return re.findall(r'"\./libs/([a-z][a-z-]*)"', path.read_text())


def stage(root, namespace, package, libs, stage_dir):
    """Copy each package into its own directory under a name the chain can resolve.

    Returns one step per package, in publication order: libraries first, the realm last.
    """
    steps = []
    for name in libs:
        source = root / "libs" / name
        if not source.is_dir():
            raise DeployError(f"{source} does not exist; nothing to publish as {name}")
        target = stage_dir / "p" / name
        target.mkdir(parents=True)
        (target / "gnomod.toml").write_text(
            f'module = "gno.land/p/{namespace}/{name}"\ngno = "0.9"\n')
        for path in gno_files(source):
            (target / path.name).write_text(path.read_text())
        steps.append({"kind": "package", "name": name,
                      "pkgpath": f"gno.land/p/{namespace}/{name}", "dir": target})

    target = stage_dir / "r" / package.rsplit("/", 1)[-1]
    target.mkdir(parents=True)
    (target / "gnomod.toml").write_text(f'module = "{package}"\ngno = "0.9"\n')
    for path in gno_files(root):
        (target / path.name).write_text(rewrite(path.read_text(), TEMPLATE_PREFIX, namespace))
    steps.append({"kind": "realm", "name": package.rsplit("/", 1)[-1], "pkgpath": package,
                  "dir": target})

    for step in steps:
        step["bytes"] = sum(path.stat().st_size for path in sorted(step["dir"].iterdir()))
        step["files"] = len(list(step["dir"].iterdir()))
    return steps


def namespace_of(package):
    parts = package.split("/")
    if len(parts) < 4 or parts[0] != "gno.land" or parts[1] not in ("r", "p"):
        raise DeployError(f"{package} is not a gno.land package path")
    return parts[2]


def address_of(keybase, key):
    addresses = chain.addresses(keybase)
    if key not in addresses:
        raise DeployError(f"the project keybase has no key named {key!r}; it has "
                          + ", ".join(sorted(addresses)))
    return addresses[key]


def command_line(step, net, key, keybase):
    return ("gnokey maketx addpkg"
            f" -home {keybase} -insecure-password-stdin"
            f" -pkgpath {step['pkgpath']} -pkgdir {step['dir']}"
            f" -gas-fee {gas_fee()}ugnot -gas-wanted {GAS_WANTED}"
            f" -chainid {net['chainid']} -remote {net['remote']} {key}")


def estimate(steps, transactions=None):
    transactions = len(steps) if transactions is None else transactions
    storage = sum(step["bytes"] for step in steps) * STORAGE_UGNOT_PER_BYTE
    fees = transactions * gas_fee()
    return {"storage": storage, "fees": fees, "total": storage + fees,
            "gnot": (storage + fees) / 1e6}


def balance(address, net):
    completed = chain.gnokey("query", "-remote", net["remote"],
                            "-data", "bank/balances/" + address, "bank/balances/" + address,
                            check=False)
    text = completed.stdout + completed.stderr
    match = re.search(r"(\d+)ugnot", text.replace(" ", ""))
    return int(match.group(1)) if match else None


def publish(step, net, key, keybase, password):
    completed = chain.gnokey("maketx", "addpkg",
                             "-home", str(keybase), "-insecure-password-stdin",
                             "-pkgpath", step["pkgpath"], "-pkgdir", str(step["dir"]),
                             "-gas-fee", f"{gas_fee()}ugnot", "-gas-wanted", str(GAS_WANTED),
                             "-chainid", net["chainid"], "-remote", net["remote"], key,
                             stdin=password + "\n", check=False)
    text = (completed.stdout + completed.stderr).strip()
    if completed.returncode:
        raise DeployError(f"{step['pkgpath']} was refused: " + text[-900:])
    height = re.search(r"HEIGHT:\s+(\d+)", text)
    tx_hash = re.search(r"TX HASH:\s+(\S+)", text)
    return {"pkgpath": step["pkgpath"], "height": int(height.group(1)) if height else None,
            "hash": tx_hash.group(1) if tx_hash else None, "output": text[-900:]}


def deployed(pkgpath, net, timeout=90.0):
    """Wait until the chain answers for the package, or say it never did.

    A testnet enables a package a few seconds after its transaction is included, so the
    read that proves a deploy is a poll rather than the transaction's own exit code.
    """
    deadline = time.time() + timeout
    last = ""
    while time.time() < deadline:
        completed = chain.gnokey("query", "-remote", net["remote"],
                                 "-data", pkgpath + "/gnomod.toml", "vm/qfile", check=False)
        last = (completed.stdout + completed.stderr).strip()
        if completed.returncode == 0 and "gno.land" in last:
            return True, last[-300:]
        time.sleep(3)
    return False, last[-300:]


def run(root, net_name, key="requester", libs=None, broadcast=False, timeout=90.0, keep=False,
        as_declared=False):
    """Plan, and with `broadcast`, send. Returns the record a caller can print or store."""
    root = pathlib.Path(root).resolve()
    net = network(net_name)
    record = project.load(root)
    declared = record.get("package")
    if not declared:
        raise DeployError(f"{root}/.realm/project.json names no package; was it scaffolded by `realm init`?")

    keybase = project.keybase(root)
    if not keybase.exists():
        raise DeployError(f"{root} has no keybase at {keybase}")
    address = address_of(keybase, key)
    # None means "whatever the project's workspace names"; an empty list means "publish none",
    # which is what a second publish under the same address needs: the libraries are already on
    # chain at that namespace, and a package there cannot be replaced.
    if libs is None:
        libs = declared_libraries(root)

    # Every account owns gno.land/r/<address> and nothing else without registering a name, so
    # that is where a deploy goes unless the caller says the declared path is already theirs.
    element = declared.rsplit("/", 1)[-1]
    declared_namespace = namespace_of(declared)
    if as_declared:
        package, namespace, note = declared, declared_namespace, \
            f"the declared path, under the namespace {declared_namespace!r}"
    elif declared_namespace == address:
        package, namespace, note = declared, address, "the account's own namespace"
    else:
        package, namespace = f"gno.land/r/{address}/{element}", address
        note = (f"the account's own namespace; {declared_namespace!r} would need a registered name, "
                "which is the owner's decision rather than a step here")

    stage_dir = pathlib.Path(tempfile.mkdtemp(prefix="realm-deploy-"))
    try:
        steps = stage(root, namespace, package, libs, stage_dir)
        prices = estimate(steps)
        result = {"network": net_name, "chainid": net["chainid"], "remote": net["remote"],
                  "package": package, "declared": declared, "namespace": namespace,
                  "namespace_note": note, "signer": {key: address}, "stage": str(stage_dir),
                  "steps": [{k: v for k, v in step.items() if k != "dir"} for step in steps],
                  "estimate": prices, "broadcast": bool(broadcast), "transactions": []}

        if not broadcast:
            result["commands"] = [command_line(step, net, key, keybase) for step in steps]
            return result

        # Mainnet is the one network where a wrong flag spends value that cannot come back,
        # so the gate is the environment rather than another argument a caller can add by rote.
        if net_name == "mainnet" and os.environ.get("REALM_MAINNET_OK") != "1":
            raise DeployError(
                "a mainnet broadcast needs REALM_MAINNET_OK=1 in the environment; the deploy path "
                "is exercised on the testnet first, and mainnet stays the owner's decision")

        funds = balance(address, net)
        if net_name == "dev" and not funds:
            # The local node's genesis account pays for a rehearsal; it holds nothing of value
            # and exists in the pinned upstream source, so a developer needs no faucet for this.
            chain.fund_test_identities(keybase, project.password(root), [address])
            funds = balance(address, net)
        if funds is not None and funds < prices["total"]:
            hint = (f" The faucet is {net['faucet']}: paste {address} and pick {net['chainid']}."
                    if net["faucet"] else " This network has no faucet; it needs GNOT first.")
            raise DeployError(f"{address} holds {funds}ugnot and the estimate is "
                              f"{prices['total']}ugnot.{hint}")

        password = project.password(root)
        for index, step in enumerate(steps, 1):
            transaction = publish(step, net, key, keybase, password)
            ok, read = deployed(step["pkgpath"], net, timeout)
            transaction["deployed"] = ok
            transaction["read"] = read
            result["transactions"].append(transaction)
            if not ok:
                raise DeployError(f"{step['pkgpath']} was submitted at height "
                                  f"{transaction['height']} but never answered a read: {read}")

        path = root / ".realm" / f"deploy-{net_name}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
        result["record"] = str(path)
        return result
    finally:
        # A dry run keeps the staged directories: the commands it just printed point at them,
        # and a plan whose commands cannot run is a diagram rather than a rehearsal.
        if broadcast and not keep:
            shutil.rmtree(stage_dir, ignore_errors=True)
