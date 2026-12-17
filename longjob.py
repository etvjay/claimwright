#!/usr/bin/env python3
"""A long job's journal, and the runner that keeps it truthful.

The claim M4 makes is that a killed worker can be restarted without doing the work twice or losing
the record of what it did. That is worth nothing unless the record is the sort a restart can trust,
so the journal is append-only, one JSON object per line, flushed and fsynced per entry, and a
completion is keyed by the job rather than by the process that wrote it.

Two failures are refused rather than papered over:

  * a second completion is recorded as an `ignored` entry, so a double submission is visible in the
    journal instead of silently not happening;
  * a result after the deadline is recorded as `refuse`, never as a completion, because a late
    result that reads complete is the same lie as a crashed verifier reading as a verdict.

The completion is written under an exclusive lock file, so two runners that both decide they are the
resumer cannot both finish the job.
"""
import argparse
import hashlib
import json
import os
import sys
import time

KINDS = ("claim", "step", "complete", "refuse", "ignored")


def _now():
    return time.time()


class Journal:
    """Append-only record. Every method reads the file; nothing is cached across processes."""

    def __init__(self, path):
        self.path = path

    def append(self, kind, **fields):
        if kind not in KINDS:
            raise ValueError(f"unknown journal kind {kind!r}")
        entry = {"kind": kind, "at": _now(), **fields}
        line = json.dumps(entry, sort_keys=True) + "\n"
        fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            # O_APPEND makes the write atomic against another process; fsync makes it survive the
            # kill this module exists to survive.
            os.write(fd, line.encode())
            os.fsync(fd)
        finally:
            os.close(fd)
        return entry

    def entries(self, job=None):
        if not os.path.exists(self.path):
            return []
        out = []
        with open(self.path) as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                entry = json.loads(line)
                if job is None or entry.get("job") == job:
                    out.append(entry)
        return out

    def of_kind(self, kind, job=None):
        return [entry for entry in self.entries(job) if entry["kind"] == kind]

    def completions(self, job):
        return len(self.of_kind("complete", job))

    def completed(self, job):
        return self.completions(job) > 0

    def last_step(self, job):
        steps = [entry["step"] for entry in self.of_kind("step", job)]
        return max(steps) if steps else 0

    def refused(self, job):
        refusals = self.of_kind("refuse", job)
        return refusals[-1]["reason"] if refusals else None

    def lock(self, job, timeout=10.0):
        return _Lock(f"{self.path}.{job}.lock", timeout)

    def status(self, job):
        """One line a person or a script can read: state, steps done, completions."""
        if self.completed(job):
            state = "complete"
        elif self.refused(job):
            state = "refused"
        elif self.of_kind("claim", job):
            state = "incomplete"
        else:
            state = "unknown"
        line = (f"job={job} state={state} steps={self.last_step(job)} "
                f"completions={self.completions(job)}")
        reason = self.refused(job)
        if reason:
            line += f" reason={reason}"
        return line


class _Lock:
    """Exclusive create-and-hold. A stale lock is not cleaned up automatically on purpose: a lock
    that vanishes on its own is a lock that hides a kill rather than surviving one."""

    def __init__(self, path, timeout):
        self.path = path
        self.timeout = timeout
        self.handle = None

    def __enter__(self):
        deadline = time.monotonic() + self.timeout
        while True:
            try:
                self.handle = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                os.write(self.handle, str(os.getpid()).encode())
                return self
            except FileExistsError:
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"completion lock is held: {self.path}")
                time.sleep(0.02)

    def __exit__(self, *exc):
        if self.handle is not None:
            os.close(self.handle)
            os.unlink(self.path)
        return False


def step_digest(job, step):
    """Deterministic work. The point of the test is the record, not the arithmetic."""
    return hashlib.sha256(f"{job}:{step}".encode()).hexdigest()[:16]


def run(journal, job, steps, deadline=None, now=None, crash_after=None, out=print):
    """Run a job to a completion, a refusal, or the process this function is running in.

    `crash_after` exists so the test and the skill's failing example can kill a worker at a known
    point without a sleep: the process exits the way SIGKILL would, leaving whatever the journal
    already holds.
    """
    if steps < 1:
        raise ValueError("steps must be at least 1")
    if journal.completed(job):
        journal.append("ignored", job=job, reason="already complete")
        out(f"job={job} result=already-complete completions={journal.completions(job)}")
        return "already-complete"
    if not journal.of_kind("claim", job):
        journal.append("claim", job=job, pid=os.getpid(), steps=steps)
        out(f"job={job} claimed pid={os.getpid()}")
    done = journal.last_step(job)
    if done:
        out(f"job={job} resuming after step {done}")
    for step in range(done + 1, steps + 1):
        journal.append("step", job=job, step=step, digest=step_digest(job, step))
        if crash_after is not None and step >= crash_after:
            out(f"job={job} killed after step {step}")
            sys.stdout.flush()
            os._exit(137)
    current = _now() if now is None else now
    if deadline is not None and current > deadline:
        journal.append("refuse", job=job, reason="deadline passed")
        out(f"job={job} result=refused reason=deadline passed")
        return "refused"
    with journal.lock(job):
        # Checked again inside the lock: another runner may have completed the job between the
        # first read and here, and the second writer must lose rather than duplicate.
        if journal.completed(job):
            journal.append("ignored", job=job, reason="lost the completion race")
            out(f"job={job} result=already-complete completions={journal.completions(job)}")
            return "already-complete"
        journal.append("complete", job=job, steps=steps, digest=step_digest(job, steps))
    out(f"job={job} result=complete steps={steps} completions={journal.completions(job)}")
    return "complete"


def main(argv=None):
    parser = argparse.ArgumentParser(description="run or read a long job's journal")
    sub = parser.add_subparsers(dest="command", required=True)

    run_parser = sub.add_parser("run", help="run a job, resuming from the journal")
    run_parser.add_argument("--journal", required=True)
    run_parser.add_argument("--job", type=int, required=True)
    run_parser.add_argument("--steps", type=int, default=3)
    run_parser.add_argument("--deadline-unix", type=int, default=None)
    run_parser.add_argument("--now", type=int, default=None, help="clock override for a late test")
    run_parser.add_argument("--crash-after", type=int, default=None,
                            help="exit as a killed process would, after this step")

    status_parser = sub.add_parser("status", help="print the journal's state for one job")
    status_parser.add_argument("--journal", required=True)
    status_parser.add_argument("--job", type=int, required=True)

    show_parser = sub.add_parser("show", help="print every entry, in order")
    show_parser.add_argument("--journal", required=True)

    args = parser.parse_args(argv)
    journal = Journal(args.journal)
    if args.command == "run":
        result = run(journal, args.job, args.steps, deadline=args.deadline_unix, now=args.now,
                     crash_after=args.crash_after)
        return 1 if result == "refused" else 0
    if args.command == "status":
        print(journal.status(args.job))
        return 0 if journal.completed(args.job) else 1
    for entry in journal.entries():
        print(json.dumps(entry, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
