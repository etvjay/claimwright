#!/usr/bin/env python3
"""Keeper policy: which windows are due, which were missed, and what to submit.

The scheduler answers "should this window have a job". A keeper has to answer the harder question
after a night of downtime: which windows went by with nothing in them. A missed window that is only
missing from a log is a missed window nobody can price, so it is reported explicitly and recorded.
"""
import argparse
import json
import os
import sys
import time

DEFAULT_INTERVAL = 60


def window_id(interval_seconds, unix_seconds):
    if interval_seconds < 1:
        raise ValueError("interval must be a positive number of seconds")
    if unix_seconds < 0:
        raise ValueError("unix time must not be negative")
    return str(unix_seconds // interval_seconds)


def due_window(interval, now):
    return window_id(interval, now)


def missed_windows(interval, since, now, existing):
    """Every window between `since` and `now` that has no job. `now` itself is due, not missed."""
    if since > now:
        raise ValueError("since must not be after now")
    first = int(window_id(interval, since))
    last = int(window_id(interval, now))
    existing = set(existing)
    return [str(window) for window in range(first, last) if str(window) not in existing]


def plan(interval, now, existing, since=None, submitted=""):
    """What the keeper should do now, and what it should report as missed."""
    existing = list(existing)
    due = due_window(interval, now)
    missed = missed_windows(interval, since, now, existing) if since is not None else []
    action = "skip" if due in existing else "request"
    return {"due": due, "action": action, "missed": missed,
            "submit": due if action == "request" else ""}


def record(path, entry):
    """Append the keeper's own decision, so a restart can see what it already did."""
    line = json.dumps({"at": time.time(), **entry}, sort_keys=True) + "\n"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(fd, line.encode())
        os.fsync(fd)
    finally:
        os.close(fd)


def main(argv=None):
    parser = argparse.ArgumentParser(description="decide what the keeper submits, and report gaps")
    parser.add_argument("--interval", type=int, default=DEFAULT_INTERVAL, help="seconds per window")
    parser.add_argument("--now", type=int, help="unix seconds; defaults to the wall clock")
    parser.add_argument("--existing", default="", help="comma-separated window keys already on chain")
    parser.add_argument("--since", type=int, default=None,
                        help="unix seconds of the last time the keeper ran; reports windows missed since")
    parser.add_argument("--journal", default="", help="append the decision here")
    args = parser.parse_args(argv)

    now = int(time.time()) if args.now is None else args.now
    existing = [key.strip() for key in args.existing.split(",") if key.strip()]
    decision = plan(args.interval, now, existing, since=args.since)

    print(f"due={decision['due']} action={decision['action']} missed={len(decision['missed'])}")
    for window in decision["missed"]:
        print(f"missed_window={window} nothing was submitted for it")
    if decision["action"] == "request":
        print(f"submit window={decision['submit']}")
    else:
        print("this window already has a job; a restarted keeper must not repeat it")
    if args.journal:
        record(args.journal, {"kind": "decision", "interval": args.interval, "now": now,
                              "due": decision["due"], "action": decision["action"],
                              "missed": decision["missed"]})
    return 0


if __name__ == "__main__":
    sys.exit(main())
