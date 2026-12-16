#!/usr/bin/env python3
"""Scheduling policy for the job realm. No daemon and no clock of its own."""

import argparse
import time


def window_id(interval_seconds, unix_seconds):
    if interval_seconds < 1:
        raise ValueError("interval must be a positive number of seconds")
    if unix_seconds < 0:
        raise ValueError("unix time must not be negative")
    return str(unix_seconds // interval_seconds)


def plan(existing_keys, window):
    return "skip" if window in existing_keys else "request"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--interval", type=int, required=True, help="seconds per window")
    parser.add_argument("--existing", default="", help="comma-separated keys already on chain")
    parser.add_argument("--now", type=int, help="unix seconds; defaults to the wall clock")
    args = parser.parse_args()
    now = int(time.time()) if args.now is None else args.now
    window = window_id(args.interval, now)
    # An operator pasting `--existing "1, 2"` means keys 1 and 2; without the trim
    # the second key is " 2" and the policy answers request for a window that exists.
    existing = [key.strip() for key in args.existing.split(",") if key.strip()]
    action = plan(existing, window)
    print(f"window={window} action={action}")
    if action == "request":
        print("the next job for this window should use key", window)
    else:
        print("this window already has a job; a restarted scheduler must not repeat it")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
