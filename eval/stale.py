#!/usr/bin/env python3
"""stale.py — measure what one graded change does to the grade, in a clone, twice.

The claim in the README's third paragraph is about the harness, not the product: nothing in the
realm or the worker shows that a moved artefact invalidates the evidence. So it is measured rather
than asserted. This script clones the tree into a temporary directory, grades the clone with the
reads collected for this commit, appends one line to a graded file, commits it, and grades it again.
Both grades, both digests and every read-dependent criterion's verdict are printed.

Run inside `collect.py` it must come after every other read is written: it copies the reads from
this working tree into the clone, because the clone can only be graded with reads that name the tree
it holds. A clone graded with reads from another commit is not a measurement of the guard, so the
run refuses rather than printing a baseline it cannot attribute.

    python3 eval/stale.py                 # measure (writes the numbers a reader can check)
    python3 eval/stale.py --check-readme  # does the README quote the measured numbers?

The second mode is what criterion CL13 runs: the sentence and the measurement agree, or the
criterion fails. A README quoting last month's measurement fails here rather than passing quietly.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GRADED_FILE = "realm/cli.py"
APPENDED = "\n# one appended line, so the guard can be measured.\n"
GIT_ID = ["-c", "user.name=realm-probe", "-c", "user.email=probe@invalid"]


def grade(clone):
    """Grade the clone and return (report, stale-set, read-dependent ids)."""
    run = subprocess.run([sys.executable, "run.py", "--strict"],
                         cwd=os.path.join(clone, "eval"),
                         capture_output=True, text=True, timeout=1800)
    with open(os.path.join(clone, "eval", "report.json")) as handle:
        report = json.load(handle)
    stale = {r["id"] for r in report["results"]
             if (r.get("read") or "").startswith("stale read")}
    return report, stale, run.returncode


def tree_digest(clone):
    """The guard's own digest, recomputed where the guard recomputes it."""
    return subprocess.run([sys.executable, "treedigest.py"], cwd=os.path.join(clone, "eval"),
                          check=True, capture_output=True, text=True).stdout.strip()


def criteria(clone):
    with open(os.path.join(clone, "eval", "criteria.json")) as handle:
        return json.load(handle)["criteria"]


def measure():
    clone = os.path.join(tempfile.mkdtemp(prefix="realm-stale-"), "clone")
    try:
        subprocess.run(["git", "clone", "--quiet", REPO, clone], check=True,
                       capture_output=True, text=True)
        commit = subprocess.run(["git", "-C", clone, "rev-parse", "HEAD"], check=True,
                                capture_output=True, text=True).stdout.strip()
        # The reads this tree was graded with, not whatever the last commit happened to carry.
        shutil.copytree(os.path.join(REPO, "eval", "reads"),
                        os.path.join(clone, "eval", "reads"), dirs_exist_ok=True)
        # The guard's own read is left out of the clone. A criterion that grades this measurement
        # cannot also be part of the baseline it grades: on the first collection its read does not
        # exist yet, and on every later one it names an older tree. The clone grades CL13 as a
        # missing read, which is a fail rather than a stale read, and the numbers the README quotes
        # (the read-dependent count and the score after the move) do not depend on it.
        own = os.path.join(clone, "eval", "reads", "stale.txt")
        if os.path.exists(own):
            os.remove(own)
        shutil.copy2(os.path.join(REPO, "eval", "artefact.txt"),
                     os.path.join(clone, "eval", "artefact.txt"))

        before, stale_before, _ = grade(clone)
        if stale_before:
            print(f"refused: the clone was not green before the move — {len(stale_before)} "
                  f"stale read(s): {', '.join(sorted(stale_before))}")
            print("a clone graded with reads from another commit measures the reads, not the guard")
            return 2
        digest_before = tree_digest(clone)
        deps = [c["id"] for c in criteria(clone) if "read.sh" in c["check"]["run"]]
        total = len(criteria(clone))

        with open(os.path.join(clone, GRADED_FILE), "a") as handle:
            handle.write(APPENDED)
        subprocess.run(["git", "-C", clone, *GIT_ID, "commit", "-qam", "probe: one appended line"],
                       check=True, capture_output=True, text=True)
        moved = subprocess.run(["git", "-C", clone, "rev-parse", "--short", "HEAD"], check=True,
                               capture_output=True, text=True).stdout.strip()

        after, stale_after, _ = grade(clone)
        digest_after = tree_digest(clone)
        failed_deps = {r["id"] for r in after["results"]
                       if r["id"] in deps and r["verdict"] != "pass"}

        def line(label, report):
            score = report["overall"]["score"]
            counts = report["counts"]
            return (f"{label}: total = {score:.2f} / 100  "
                    f"(pass {counts['pass']} · fail {counts['fail']} · "
                    f"blocked {counts['blocked']})")

        print(f"clone: {clone}")
        print(f"commit under test: {commit}")
        print(line("before", before))
        print(f"appended: one line in {GRADED_FILE}, committed as {moved}")
        print(line("after", after))
        print(f"digest: {digest_before} -> {digest_after}")
        print(f"READ-DEPENDENT {len(deps)} of {total} criteria resolve a collected read")
        print(f"STALE {len(failed_deps)} of {len(deps)} read-dependent criteria failed after the "
              f"move")
        print(f"SCORE {before['overall']['score']:.2f} -> {after['overall']['score']:.2f}")

        if len(failed_deps) != len(deps):
            print("failed: a read-dependent criterion survived the move: "
                  + ", ".join(sorted(set(deps) - failed_deps)))
            return 1
        if after["overall"]["score"] >= 25:
            print(f"failed: the grade after the move is {after['overall']['score']:.2f}, "
                  f"which is not a fall worth the claim")
            return 1
        return 0
    finally:
        shutil.rmtree(os.path.dirname(clone), ignore_errors=True)


def check_readme():
    """Compare the README sentence with the read. Prints both sides, whatever the verdict."""
    read = os.path.join(REPO, "eval", "reads", "stale.txt")
    if not os.path.exists(read):
        print(f"missing read: {read} (run: python3 eval/collect.py)")
        return 2
    text = open(read).read()
    deps = re.search(r"^READ-DEPENDENT (\d+) of (\d+)", text, re.M)
    score = re.search(r"^SCORE ([\d.]+) -> ([\d.]+)$", text, re.M)
    if not deps or not score:
        print("the read does not carry the two lines this check compares: "
              "READ-DEPENDENT n of m, and SCORE before -> after")
        return 2
    want = [f"{deps.group(1)} of the {deps.group(2)} criteria",
            f"falls to **{score.group(2)}**"]
    print(f"read: {deps.group(0)}; {score.group(0)}")
    readme = open(os.path.join(REPO, "README.md")).read()
    for phrase in want:
        if phrase not in readme:
            print(f"README does not quote: {phrase}")
            return 1
        print(f"README quotes: {phrase}")
    return 0


if __name__ == "__main__":
    if "--check-readme" in sys.argv[1:]:
        raise SystemExit(check_readme())
    raise SystemExit(measure())
