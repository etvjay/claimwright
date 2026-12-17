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
RELEASE = "v1.9.0"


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
SOURCE_COMMIT = "fc88fda087bf7cc548bf725bde006feff7643ce9"

# Digests from the release CHECKSUMS.txt, recorded when the environment was
# first prepared. They pin the bytes this lab is known to run; a checksum from
# the same release is not independent provenance of the publisher. For v1.9.0
# they were recorded on 2026-12-17 by downloading each binary, hashing it here,
# and requiring the two to agree, with the tag's commit (fc88fda08) cross-checked
# against the mainnet upgrade ledger, which names the same commit.
BINARIES = {
    "gno_linux_amd64": "2831aae2dfb147ea5b11d444f216cbc460b2c9fdabac8a53a8663eadb5aea10c",
    "gnokey_linux_amd64": "5a46d2f3b12e9bfc7551e768eb26c88a5419062f375752512118933718d99d97",
    "gnodev_linux_amd64": "c4a211c196d9d18820fca3bf84c4fea4a610b21a3577b122cdd41673d4cae9c2",
    "gnoland_linux_amd64": "6569d1fba3644e52185fda3d6edfecf2d3e7df62668b3ce32cbaa9d96515df8c",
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
    # v1.9.0's `gno` panics instead of guessing when GNOROOT is unset, so the check supplies
    # the checkout the digest above just pinned rather than trusting the caller's environment.
    env = dict(os.environ, GNOROOT=str(SOURCE_DIR))
    for name in ("gno_linux_amd64", "gnokey_linux_amd64"):
        result = subprocess.run([str(TOOLS / name), "version"], capture_output=True, text=True,
                                env=env)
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
