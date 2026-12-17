#!/usr/bin/env python3
"""Collect the reads the eval grades on, once, and record what commit they belong to.

Every criterion in criteria.json is a shell check. Each one asserts a literal line
from a file in eval/reads/ *and* that the file's header names the commit under
test, so a read taken at another commit cannot pass.

Usage:
    python3 eval/collect.py             # fast stages: manifest, unit, realm, ledger, scheduler, gates, runner-contract, container-check
    python3 eval/collect.py --rebuild   # also prove a clean clone reaches GATES 6/6

The container gate's expensive half is not here: `eval/container/reproduce.sh` runs it
and rewrites `reads/container-gate.txt`; `container-check` only verifies that archive
still names this toolkit.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import time

from treedigest import tree_digest as product_digest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVAL = os.path.join(ROOT, "eval")
READS = os.path.join(EVAL, "reads")
sys.path.insert(0, ROOT)
import setup  # noqa: E402  (path set above)

TOOLS = str(setup.TOOLS)
GNO = os.path.join(TOOLS, "gno_linux_amd64")
SOURCE = os.path.join(TOOLS, "gno-src")
ENV = {**os.environ, "GNOROOT": SOURCE}


def git(*args):
    return subprocess.run(["git", "-C", ROOT, *args],
                          capture_output=True, text=True, check=True).stdout.strip()


def tree_digest():
    """The digest of the graded artefact, defined once in treedigest.py for all three callers."""
    return product_digest()


DIGEST = None  # the product tree digest of the run, set by main() before any stage records


def record(name, command, completed, started, extra=None):
    # The reads are published with the repository, so they name the checkout as $REPO
    # rather than the machine it happened to run on.
    shown = command.replace(ROOT, "$REPO")
    lines = [
        f"# command: {shown}",
        # The guard is the digest, not the sha: a commit that only touches eval/ leaves it
        # alone, so committing the report cannot invalidate the reads the report cites.
        f"# artefact: {DIGEST}",
        f"# commit: {git('rev-parse', 'HEAD')}",
        f"# exit: {completed.returncode}",
        f"# seconds: {time.monotonic() - started:.1f}",
    ]
    if extra:
        lines.extend(f"# {key}: {value}" for key, value in extra.items())
    text = ((completed.stdout or "") + (completed.stderr or "")).replace(ROOT, "$REPO")
    with open(os.path.join(READS, f"{name}.txt"), "w") as handle:
        handle.write("\n".join(lines) + "\n" + text)
    print(f"{name}: exit {completed.returncode}, {len(text)} bytes", flush=True)
    return completed.returncode


def run(name, command, cwd=ROOT, env=ENV, timeout=1800, extra=None):
    started = time.monotonic()
    completed = subprocess.run(command, cwd=cwd, env=env, capture_output=True,
                               text=True, timeout=timeout)
    return record(name, " ".join(command), completed, started, extra)


def gno_version():
    """The pinned client's own version string, asked in the environment it needs.

    v1.9.0's `gno` panics instead of guessing when GNOROOT is unset, and a panic writes nothing
    to stdout: the manifest would have recorded an empty field as a fact about the toolchain.
    """
    completed = subprocess.run([GNO, "version"], capture_output=True, text=True,
                               env=dict(ENV, GNOROOT=SOURCE))
    output = completed.stdout.strip().replace("\n", " ")
    if completed.returncode or not output:
        raise SystemExit("`gno version` failed, so the manifest would name no toolchain:\n"
                         + (completed.stderr or "")[-600:])
    return output


def main(argv):
    os.makedirs(READS, exist_ok=True)
    ready = subprocess.run([sys.executable, os.path.join(ROOT, "setup.py"), "--check"],
                           cwd=ROOT, capture_output=True, text=True)
    if ready.returncode:
        print("toolchain is not provisioned; the run is void, not low", file=sys.stderr)
        print(ready.stdout + ready.stderr, file=sys.stderr)
        return 3

    commit = git("rev-parse", "HEAD")
    digest = tree_digest()
    global DIGEST
    DIGEST = digest
    hashes = subprocess.run(["sha256sum", "evidence_gateway/evidence.gno",
                             "evidence_gateway/evidence_test.gno", "evidence_worker.py",
                             "test_evidence_worker.py", "run_evidence.py", "verify.py",
                             "setup.py", "test_setup.py", "test_toolkit.py"],
                            cwd=ROOT, capture_output=True, text=True, check=True).stdout
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    # Asked before the artefact file is opened, so a missing toolchain leaves the previous
    # manifest intact rather than a truncated one that reads as a recorded fact.
    gno_running = gno_version()
    with open(os.path.join(READS, "manifest.txt"), "w") as handle:
        handle.write(f"# commit: {commit}\n# artefact_sha256: {digest}\n"
                     f"# timestamp: {stamp}\n{hashes}")
    with open(os.path.join(EVAL, "artefact.txt"), "w") as handle:
        handle.write(
            "# What was graded. artefact_sha256 is sha256 of `git ls-tree -r HEAD` over the\n"
            "# product paths (eval/ excluded): every graded blob, and nothing the instrument adds.\n"
            f"commit: {commit}\n"
            f"artefact: git tree listing at {commit}\n"
            f"artefact_sha256: {digest}\n"
            f"timestamp: {stamp}\n"
            "environment.os: " + " ".join(os.uname()) + "\n"
            "environment.python: " + sys.version.split()[0] + "\n"
            "environment.gno: " + gno_running + "\n"
            "environment.chain: realm-ai-local (disposable local node)\n")
    print(f"manifest: {commit} tree {digest}", flush=True)

    codes = []
    codes.append(run("setup-check", [sys.executable, "setup.py", "--check"]))
    codes.append(run("unit", [sys.executable, "-m", "unittest", "-v",
                              "test_evidence_worker", "test_live_worker",
                              "test_openrouter_probe", "test_scheduler", "test_setup",
                              "test_toolkit", "test_longjob", "test_keeper"]))
    codes.append(run("realm", [GNO, "test", "-root-dir", SOURCE, "-v", "."],
                     cwd=os.path.join(ROOT, "evidence_gateway")))
    # The ledger is a second module, so its tests are named in their own read: the realm-test gate
    # covers it, but a gate that prints PASS does not say which seven tests carried it.
    codes.append(run("ledger", [GNO, "test", "-root-dir", SOURCE, "-v", "."],
                     cwd=os.path.join(ROOT, "finance_ledger")))
    # The registry is a module of its own, so its refusals are named in their own read: a gate that
    # says PASS for evidence_gateway does not say which state-machine cases carried it.
    codes.append(run("jobs", [GNO, "test", "-root-dir", SOURCE, "-v", "."],
                     cwd=os.path.join(ROOT, "realm", "jobs")))
    # The failure battery answers the question a green test run does not: what happens when the
    # ledger is asked for something it must refuse. Its tally is collected by name.
    codes.append(run("finance-battery",
                     [GNO, "test", "-root-dir", SOURCE, "-v", "-run", "TestFinanceBattery", "."],
                     cwd=os.path.join(ROOT, "finance_ledger")))
    # The composing realm is where the edges are: a realm asking another realm for work, and the
    # refusals that stop one realm spending another's authority.
    codes.append(run("compose", [GNO, "test", "-root-dir", SOURCE, "-v", "."],
                     cwd=os.path.join(ROOT, "compose")))
    codes.append(run("lint", [GNO, "lint", "-root-dir", SOURCE, "."],
                     cwd=os.path.join(ROOT, "evidence_gateway")))
    codes.append(run("scheduler", [sys.executable, "scheduler.py", "--interval", "60",
                                   "--now", "1797334500"]))
    codes.append(run("scheduler-skip", [sys.executable, "scheduler.py", "--interval", "60",
                                        "--now", "1797334500", "--existing", "29955575"]))
    # The keeper answers a question the scheduler does not: which windows went by empty. A gap that
    # only appears in a log is a gap nobody can price, so it is collected as its own read.
    codes.append(run("keeper", [sys.executable, "keeper.py", "--interval", "60",
                                "--now", "1797334680", "--since", "1797334500"]))
    # The skills are prose until their examples run: one execution, collected once, read by both
    # the toolkit criterion and the realm-job criterion that names the long-running-jobs skill.
    # The five libraries answer "what does this refuse" one package at a time; the gate says PASS
    # for all of them but never names the refusals a reader is being asked to believe.
    # A package can pass here and be absent from a clone: git, not the filesystem, is the authority.
    codes.append(run("tracked", [sys.executable, os.path.join(EVAL, "tracked.py")]))
    codes.append(run("libs", ["sh", os.path.join(EVAL, "libs.sh")], timeout=1800))
    # The demo is the story a reader is asked to believe, so it runs in the eval rather than being
    # typed into a document: the transcript in the report is generated.
    codes.append(run("demo", ["sh", os.path.join(ROOT, "demo", "run.sh")], timeout=1200))
    # A deploy is the one operation that spends, so it is rehearsed on a local node and checked
    # for the two rules that make a wrong flag cheap: nothing signs without --broadcast, and the
    # mainnet path stays closed unless the environment opens it.
    codes.append(run("deploy", [sys.executable, os.path.join(EVAL, "deploy.py")], timeout=1200))
    # The page names a public chain, so the record it names is checked against the page: a claim
    # about what is deployed is the one kind that a reader can verify without this machine.
    codes.append(run("onyx", [sys.executable, os.path.join(EVAL, "onyx.py")], timeout=120))
    # The recording is the one claim nothing here can verify by reading it, so the read checks what
    # is checkable: the file, its shape, and the link a reader follows.
    codes.append(run("recording", [sys.executable, os.path.join(EVAL, "recording.py")], timeout=120))
    codes.append(run("skills", ["sh", os.path.join(EVAL, "skills.sh")], timeout=1200))
    codes.append(run("gates", [sys.executable, "verify.py"], timeout=1800))
    # The runner is the instrument every other verdict comes from, so its own rules are
    # collected like any other read rather than taken on the runner's word.
    codes.append(run("runner-contract", [sys.executable, os.path.join(EVAL, "runner_contract.py")],
                     timeout=300))
    # Offline half of the container gate: the archived read must still be about the
    # toolkit in this tree. The expensive half is eval/container/reproduce.sh.
    codes.append(run("container-check", ["sh", os.path.join(EVAL, "container", "check.sh")]))

    if "--rebuild" in argv:
        scratch = tempfile.mkdtemp(prefix="realm-ai-eval-")
        clone = os.path.join(scratch, "clone")
        try:
            subprocess.run(["git", "clone", "--quiet", ROOT, clone], check=True,
                           capture_output=True, text=True)
            started = time.monotonic()
            setup = subprocess.run([sys.executable, "setup.py"], cwd=clone,
                                   capture_output=True, text=True, timeout=1800)
            record("rebuild-setup", "python3 setup.py (clean clone)", setup, started)
            started = time.monotonic()
            gates = subprocess.run([sys.executable, "verify.py"], cwd=clone,
                                   capture_output=True, text=True, timeout=3600)
            record("rebuild-gates", "python3 verify.py (clean clone)", gates, started)
            codes.append(setup.returncode or gates.returncode)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    # The README's claim about the guard is about the harness, so it is measured here: a clone is
    # graded, one graded line is appended and committed, and it is graded again. Deliberately after
    # every other read, including the rebuild: the clone is graded with the reads this run wrote,
    # and a read from another commit would measure the reads rather than the guard.
    if "--rebuild" in argv:
        codes.append(run("stale", [sys.executable, os.path.join(EVAL, "stale.py")], timeout=1800))

    print("collect: " + ("ok" if not any(codes) else f"{sum(c != 0 for c in codes)} stage(s) nonzero"))
    return 0 if not any(codes) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
