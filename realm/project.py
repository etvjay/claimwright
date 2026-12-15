"""A toolkit project on disk: its layout, its keybase, its build record, its bundles."""

import hashlib
import json
import os
import pathlib
import subprocess
import time

from . import toolchain

STATE = ".realm"
PROJECT = STATE + "/project.json"
RECORD = STATE + "/build-record.json"
BUNDLES = STATE + "/bundles"
KEYBASE = STATE + "/keybase"
PASSWORD = KEYBASE + "/password"


class ProjectError(Exception):
    pass


def find(start=None):
    """Walk up from `start` to the directory holding .realm/project.json."""
    here = pathlib.Path(start or os.getcwd()).resolve()
    for candidate in [here, *here.parents]:
        if (candidate / PROJECT).exists():
            return candidate
    raise ProjectError("no realm project here: run `realm init <dir>` or move inside one")


def load(root):
    with open(pathlib.Path(root) / PROJECT) as handle:
        return json.load(handle)


def save(root, data):
    path = pathlib.Path(root) / PROJECT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")


def keybase(root):
    """The project's own keybase, refused if the path escapes the project.

    Every command takes its keys from here and nowhere else, so an operator's
    ambient gno home can never be read, written or signed with by accident.
    """
    root = pathlib.Path(root).resolve()
    path = (root / KEYBASE).resolve()
    if root not in path.parents:
        raise ProjectError(f"refusing a keybase outside the project: {path}")
    return path


def password(root):
    path = pathlib.Path(root) / PASSWORD
    if not path.exists():
        raise ProjectError(f"no test password at {path}; run `realm init` again")
    return path.read_text().strip()


def mode_of(path):
    return oct(pathlib.Path(path).stat().st_mode & 0o777)


def digests(root):
    """sha256 of every project file except the toolkit's own state and git metadata."""
    root = pathlib.Path(root)
    found = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(root)
        if relative.parts[0] in (".realm", ".git") or path.suffix == ".pyc":
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        found[str(relative)] = digest
    return found


def git_commit(root):
    completed = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"],
                               capture_output=True, text=True)
    return completed.stdout.strip() if completed.returncode == 0 else ""


def write_record(root, record):
    path = pathlib.Path(root) / RECORD
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2) + "\n")
    return path


def read_record(root):
    path = pathlib.Path(root) / RECORD
    if not path.exists():
        raise ProjectError(f"no build record at {path}; run `realm test` first")
    return json.loads(path.read_text())


def write_bundle(root, step):
    """A failure bundle: the command, its exit, and the sources it ran against.

    Replay refuses when those sources no longer hash the same, because a failure
    reproduced against different code says nothing about the original.
    """
    directory = pathlib.Path(root) / BUNDLES
    directory.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    path = directory / f"{stamp}-{step['name']}.json"
    payload = {**step,
               "source": digests(root),
               "toolchain": toolchain.summary()}
    path.write_text(json.dumps(payload, indent=2) + "\n")
    return path


def latest_bundle(root):
    directory = pathlib.Path(root) / BUNDLES
    if not directory.is_dir():
        raise ProjectError("no replay bundles yet: they are written when a step fails")
    bundles = sorted(directory.glob("*.json"))
    if not bundles:
        raise ProjectError("no replay bundles yet: they are written when a step fails")
    return bundles[-1]
