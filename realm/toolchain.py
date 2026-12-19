"""Locate or provision the pinned Gno toolchain.

The pins are written once, in `setup.py`, and read from there: a second copy of a
digest is a second thing that can rot. This module only decides *where* the bytes
live — `$REALM_HOME/toolchain/gno-<release>/` — and verifies them before use.

Nothing here runs a downloaded binary before its digest matches the pin.
"""

import os
import pathlib
import platform
import subprocess
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import setup as pins  # noqa: E402  (path is set above on purpose)

RELEASE = pins.RELEASE
SOURCE_COMMIT = pins.SOURCE_COMMIT
BINARIES = pins.BINARIES
NAMES = tuple(BINARIES)


class ToolchainError(Exception):
    pass


# Every pinned binary is a linux-amd64 build. The npm manifest deliberately does not
# refuse other hosts at install time, so the refusal belongs here, before a download.
SUPPORTED_SYSTEM = "Linux"
SUPPORTED_MACHINES = ("x86_64", "amd64")


def host():
    """The host this runtime is on, as (system, machine). A seam, so the guard is testable."""
    return platform.system(), platform.machine()


def unsupported_host(system=None, machine=None):
    """Why the pins cannot run here, or "" when they can. Names the host it found."""
    if system is None or machine is None:
        system, machine = host()
    if system == SUPPORTED_SYSTEM and machine in SUPPORTED_MACHINES:
        return ""
    return f"the pinned toolchain is linux/amd64 only, and this host is {system.lower()}/{machine}"


def home():
    return pathlib.Path(os.environ.get("REALM_HOME", str(pathlib.Path.home() / ".realm")))


def root():
    # The pins and the location both live in setup.py: a second copy of either can rot.
    return pins.tools_dir()


def source():
    return root() / "gno-src"


def paths():
    found = {name: root() / name for name in NAMES}
    found["src"] = source()
    return found


def state():
    """What is present and correct, without changing anything."""
    rows = []
    for name in NAMES:
        path = root() / name
        if not path.exists():
            rows.append((name, "missing", ""))
        else:
            actual = pins.sha256(path)
            rows.append((name, "ok" if actual == BINARIES[name] else "mismatch", actual))
    src = source()
    if (src / ".git").exists():
        head = subprocess.run(["git", "-C", str(src), "rev-parse", "HEAD"],
                              capture_output=True, text=True)
        actual = head.stdout.strip()
        rows.append(("gno-src", "ok" if actual == SOURCE_COMMIT else "mismatch", actual))
    else:
        rows.append(("gno-src", "missing", ""))
    return rows


def ready():
    return all(row[1] == "ok" for row in state())


def provision(stream=None):
    """Download and verify whatever is missing, then check the result."""
    stream = stream or sys.stdout
    problem = unsupported_host()
    if problem:
        raise ToolchainError(problem + "; run the toolkit on linux/amd64, or in a linux/amd64 container")
    for name in NAMES:
        path = root() / name
        if path.exists() and pins.sha256(path) == BINARIES[name]:
            print(f"ok       {name}", file=stream)
            continue
        if path.exists():
            print(f"replace  {name} (digest mismatch)", file=stream)
            path.unlink()
        print(f"fetch    {name}", file=stream)
        root().mkdir(parents=True, exist_ok=True)
        pins.download(pins.BASE_URL + name, path, BINARIES[name])
    _provision_source(stream)
    bad = [row for row in state() if row[1] != "ok"]
    if bad:
        raise ToolchainError("toolchain is still incomplete: " + ", ".join(row[0] for row in bad))
    print(f"toolchain ready at {root()}", file=stream)


def _provision_source(stream):
    src = source()
    if (src / ".git").exists():
        head = subprocess.run(["git", "-C", str(src), "rev-parse", "HEAD"],
                              capture_output=True, text=True)
        if head.returncode == 0 and head.stdout.strip() == SOURCE_COMMIT:
            print(f"ok       gno-src at {SOURCE_COMMIT[:12]}", file=stream)
            return
    # A directory with .git but no commit is what an interrupted first fetch
    # leaves behind, so the checkout is rebuilt rather than patched.
    if src.exists():
        import shutil
        shutil.rmtree(src)
    print(f"fetch    gno-src at {SOURCE_COMMIT[:12]}", file=stream)
    src.mkdir(parents=True)
    run = lambda *args: subprocess.run(["git", *args], cwd=str(src), check=True,
                                       capture_output=True, text=True)
    run("init", "-q")
    run("remote", "add", "origin", pins.SOURCE_REPO)
    run("fetch", "--depth", "1", "origin", SOURCE_COMMIT)
    run("checkout", "-q", "FETCH_HEAD")
    head = run("rev-parse", "HEAD").stdout.strip()
    if head != SOURCE_COMMIT:
        raise ToolchainError(f"gno-src checkout landed on {head}, expected {SOURCE_COMMIT}")


def summary():
    """What the toolkit is pinned to, as recorded in build records and bundles."""
    return {"release": RELEASE, "source_commit": SOURCE_COMMIT,
            "binaries": {name: BINARIES[name] for name in NAMES},
            "root": str(root())}


def version(binary="gno"):
    path = root() / (binary + "_linux_amd64")
    if not path.exists():
        raise ToolchainError(f"{binary} is not provisioned; run: realm doctor --provision")
    completed = subprocess.run([str(path), "version"], capture_output=True, text=True,
                               env={**os.environ, "GNOROOT": str(source())})
    if completed.returncode != 0 and not completed.stdout.strip():
        raise ToolchainError(f"{binary} at {path} did not run: "
                             f"{(completed.stderr or 'no output').strip().splitlines()[0]}")
    return completed.stdout.strip()


def env():
    return {**os.environ, "GNOROOT": str(source())}
