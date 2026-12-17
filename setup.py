#!/usr/bin/env python3
"""Provision the pinned Gno toolchain used by the lab, or verify it."""

import argparse
import hashlib
import os
import pathlib
import subprocess
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
RELEASE = "v1.8.1"


def tools_dir():
    """Where the pinned bytes live: $REALM_HOME/toolchain/gno-<release>/.

    Deliberately outside the repository. A toolchain inside it puts the whole of the
    upstream gno source — examples included — under the repository root, and `gnodev`
    treats a repository root holding a `gnowork.toml` as a workspace to walk: it panics on
    example packages before the node is ready, which took out all three chain gates the
    first time a workspace file was added. REALM_LAB_TOOLS still overrides the location for
    a scratch run, and a test that points it at a temporary directory gets a clean failure
    rather than a surprising one.
    """
    override = os.environ.get("REALM_LAB_TOOLS")
    if override:
        return pathlib.Path(override)
    home = os.environ.get("REALM_HOME") or str(pathlib.Path.home() / ".realm")
    return pathlib.Path(home) / "toolchain" / ("gno-" + RELEASE)


TOOLS = tools_dir()
SOURCE_DIR = TOOLS / "gno-src"
BASE_URL = "https://github.com/gnolang/gno/releases/download/" + RELEASE + "/"
SOURCE_REPO = "https://github.com/gnolang/gno"
SOURCE_COMMIT = "296f29ac3a70e2110bdc84c0975aa43625b31132"

# Digests from the release CHECKSUMS.txt, recorded when the environment was
# first prepared. They pin the bytes this lab is known to run; a checksum from
# the same release is not independent provenance of the publisher.
BINARIES = {
    "gno_linux_amd64": "8fd0cb38dee165891aceeb225c65d97d5ffdb4424109854472f07e45e4175d92",
    "gnokey_linux_amd64": "196938766ca6123404c415a40537cce455af0715c8b54f15445866ea95e035f6",
    "gnodev_linux_amd64": "22f8c60290440c143e4c0e041f2ff733fa35db1cce85f7ea510a42d7a9db1d3f",
    "gnoland_linux_amd64": "38ca41d2b5f971d7a98fe834a9f4437ed3203c718e687868364c74e22a2a8d37",
}


class SetupError(Exception):
    pass


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(url, destination, expected):
    partial = destination.with_name(destination.name + ".part")
    with urllib.request.urlopen(url, timeout=120) as response, open(partial, "wb") as out:
        while True:
            chunk = response.read(1 << 20)
            if not chunk:
                break
            out.write(chunk)
    actual = sha256(partial)
    if actual != expected:
        partial.unlink()
        raise SetupError(f"checksum mismatch for {destination.name}: got {actual}")
    partial.chmod(0o755 if destination.name.endswith("_amd64") else 0o644)
    partial.replace(destination)


def git(*args, cwd=None, check=True):
    # cwd is resolved at call time so a test can point SOURCE_DIR at a scratch repo.
    result = subprocess.run(["git", *args], cwd=str(cwd or SOURCE_DIR),
                            capture_output=True, text=True)
    if check and result.returncode:
        raise SetupError("git " + " ".join(args) + " failed: " + (result.stderr or result.stdout).strip())
    return result


def source_head():
    """The checked-out commit, or None when there is no repository or no commit yet.

    A network drop during the first fetch leaves .git without a HEAD; asking git
    for HEAD with check=True then raises on every later run, which is the state
    that used to require deleting the directory by hand.
    """
    if not (SOURCE_DIR / ".git").exists():
        return None
    result = git("rev-parse", "HEAD", check=False)
    return result.stdout.strip() if result.returncode == 0 else None


def ensure_binary(name, expected, check_only):
    path = TOOLS / name
    if path.exists():
        if sha256(path) == expected:
            print(f"ok       {name}")
            return
        if check_only:
            raise SetupError(f"{name} does not match the pinned digest")
        print(f"replace  {name} (digest mismatch)")
        path.unlink()
    elif check_only:
        raise SetupError(f"{name} is missing")
    else:
        print(f"fetch    {name}")
    TOOLS.mkdir(parents=True, exist_ok=True)
    download(BASE_URL + name, path, expected)


def ensure_source(check_only):
    head = source_head()
    if head == SOURCE_COMMIT:
        print(f"ok       gno-src at {SOURCE_COMMIT[:12]}")
        return
    if check_only:
        raise SetupError(f"gno-src is at {head or 'nothing'}, expected {SOURCE_COMMIT}")
    if head is None:
        print(f"fetch    gno-src at {SOURCE_COMMIT[:12]}")
        SOURCE_DIR.mkdir(parents=True, exist_ok=True)
        git("init", "-q")
        git("remote", "add", "origin", SOURCE_REPO)
    else:
        print(f"fetch    gno-src {head[:12]} -> {SOURCE_COMMIT[:12]}")
    git("fetch", "-q", "--depth", "1", "origin", SOURCE_COMMIT)
    git("checkout", "-q", "FETCH_HEAD")
    if source_head() != SOURCE_COMMIT:
        raise SetupError("gno-src checkout did not land on the pinned commit")


def check_versions():
    for name in ("gno_linux_amd64", "gnokey_linux_amd64"):
        result = subprocess.run([str(TOOLS / name), "version"], capture_output=True, text=True)
        output = (result.stdout + result.stderr).strip()
        if RELEASE not in output:
            raise SetupError(f"{name} does not report {RELEASE}: {output}")
        print(f"ok       {output}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true",
                        help="verify the pinned toolchain without downloading")
    args = parser.parse_args()
    try:
        for name, expected in BINARIES.items():
            ensure_binary(name, expected, args.check)
        ensure_source(args.check)
        check_versions()
    except (SetupError, OSError) as exc:
        print("SETUP FAILED:", exc, file=sys.stderr)
        return 1
    print("toolchain ready at", TOOLS)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
