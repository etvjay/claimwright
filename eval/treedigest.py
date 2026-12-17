#!/usr/bin/env python3
"""The product tree digest: sha256 over git's own listing of every tracked path outside eval/ and docs/.

docs/ is the published copy of the page, written from the report. Counting it would make the page
move the digest that the page reports, so republishing would invalidate the read that published it.

One implementation, three callers: `collect.py` stamps it into every read, `read.sh` recomputes it
to decide whether a read belongs to the tree under test, and `artefact.sh` prints it beside the
digest the report records. A second implementation would be a second definition of "the artefact",
and the two would drift exactly when it mattered.

Why the digest rather than the commit sha: a commit that only touches this harness leaves the
digest alone, so committing a report cannot invalidate the reads that report cites. A commit that
changes a graded file moves it, and every read goes stale — which is the guard that was wanted.

Usage:
    python3 eval/treedigest.py          # prints the digest of HEAD's product tree
"""

import hashlib
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def tree_digest(root=ROOT):
    listing = subprocess.run(["git", "-C", root, "ls-tree", "-r", "HEAD"],
                             capture_output=True, text=True, check=True).stdout
    kept = [line for line in listing.splitlines()
            if not line.split("\t", 1)[-1].startswith(("eval/", "docs/"))]
    return hashlib.sha256("".join(line + "\n" for line in kept).encode()).hexdigest()


if __name__ == "__main__":
    print(tree_digest())
