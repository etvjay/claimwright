"""The broker-only runner: one entry point, the standard library, and the broker — nothing else.

`--mode broker-only` starts this instead of the worker. It does three things the container alone
cannot: it removes the network and process modules from the import path, it removes the process
launching calls from `os`, and it runs the capsule's entry point in the same interpreter so the
broker is one import away rather than one mount away.

This is a Python-level guard. A C extension that ignores `sys.meta_path`, or a syscall made from a
module already imported, would get past it. The container's read-only root and empty network
namespace are the bound; the guard is what makes the ordinary path ("import socket") fail loudly
instead of quietly succeeding.
"""

from __future__ import annotations

import os
import runpy
import sys
from importlib.abc import MetaPathFinder

BLOCKED = (
    "socket", "ssl", "subprocess", "multiprocessing", "ctypes", "ctypes.util",
    "urllib.request", "urllib.error", "http.client", "http.server",
    "ftplib", "smtplib", "telnetlib", "xmlrpc.client", "asyncio.unix_events",
)
BLOCKED_OS = ("system", "popen", "fork", "forkpty", "execv", "execve", "execvp", "spawnv",
              "posix_spawn", "posix_spawnp")


class Refuse(MetaPathFinder):
    """Refuse by name, and say who refused."""

    def find_spec(self, fullname, path=None, target=None):
        for blocked in BLOCKED:
            if fullname == blocked or fullname.startswith(blocked + "."):
                raise ImportError(
                    f"{fullname} is blocked by the broker-only runner: this mode has no network "
                    f"and no process doors, so a capsule that needs one must ask for container mode")
        return None


def install():
    sys.meta_path.insert(0, Refuse())
    for name in BLOCKED_OS:
        if hasattr(os, name):
            setattr(os, name, _refuse(name))


def _refuse(name):
    def refuse(*args, **kwargs):
        raise OSError(f"os.{name} is blocked by the broker-only runner")
    return refuse


def main(argv):
    if len(argv) != 2:
        raise SystemExit("usage: broker_runner.py <entry point>")
    entry = argv[1]
    # The runner's own imports are done; from here the capsule sees a smaller world than a normal
    # interpreter, and the difference is the thing being demonstrated.
    install()
    for name in [n for n in sys.modules if n.split(".")[0] in BLOCKED]:
        del sys.modules[name]
    sys.argv = [entry]
    runpy.run_path(entry, run_name="__main__")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
