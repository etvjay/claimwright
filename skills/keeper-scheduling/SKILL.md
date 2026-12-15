---
name: keeper-scheduling
description: Decide whether a keeper should open the next job for this time window, using the scheduling policy that already exists. Use when writing or reviewing a keeper loop, when a restarted keeper might repeat a job, or when you need the window id a job key should carry.
---

# keeper-scheduling

There is no scheduler daemon. [`scheduler.py`](../../scheduler.py) holds the whole
policy — a window id derived from the interval and the clock, and one decision:
`request` or `skip`. The process that calls it (cron, a keeper loop, a person)
owns the clock and the retries; the policy owns the idempotency rule.

`realm` below means [`bin/realm`](../../bin/realm) in this repository: put
`bin/` on `PATH` (`export PATH="$PWD/bin:$PATH"` from the repository root),
or call it by path.

## Pinned reference

- [`scheduler.py`](../../scheduler.py) at the repository root, exercised by
  [`test_scheduler.py`](../../test_scheduler.py) and by the lab's two-window
  keeper test.
- The rule: `window_id(interval_seconds, unix_seconds) = unix_seconds //
  interval_seconds`, and `plan(existing_keys, window)` answers `skip` when the
  window is already among the keys on chain. Interval `0` or a negative time
  raises rather than guessing.
- Criteria: `TOOLKIT_CRITERIA.md` E1, E2, E4. The policy is the one in this
  repository, not a description of something unbuilt.

## Working example

[`examples/skip.sh`](examples/skip.sh) asks for the window `1797336000 // 3600`
= `499260` and passes it as an existing key, which is what a keeper that reads
the chain before it acts does.

```sh
sh skills/keeper-scheduling/examples/skip.sh
```

Observed (exit 0):

```text
window=499260 action=skip
this window already has a job; a restarted scheduler must not repeat it
```

## Failing example

[`examples/repeat.sh`](examples/repeat.sh) asks the same question with no memory
of what is on chain. The policy answers `request`, so this keeper would open a
second job for a window that already has one — and the script exits 1 on that
answer.

```sh
sh skills/keeper-scheduling/examples/repeat.sh
```

Observed (exit 1):

```text
window=499260 action=request
the next job for this window should use key 499260
FAIL: a keeper with no window history repeats a job that exists
```

## How a keeper uses it

1. Read the window keys already on chain (the realm's `requests` count or a
   `Render` read of the window key).
2. Run the policy with that list and the current time.
3. On `request`, call `Request` with the window id as the job key; the starter
   realm refuses a second job for a key that exists (`window already requested`),
   so a duplicate is refused on chain as well as in the policy.
4. On `skip`, do nothing and log the window you skipped.

Pass keys with no surrounding spaces: `scheduler.py` splits `--existing` on
commas and does not trim, so `--existing "1, 2"` looks for a key named ` 2`.

## What this does not prove

That the keeper runs, is reachable, or that its clock agrees with the chain's.
A window id is only as good as the time source that fed it, and nothing here
enforces that two keepers share one. The realm's own duplicate-key refusal is
the backstop, and it is a panic, not a queued retry.
