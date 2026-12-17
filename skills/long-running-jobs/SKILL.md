---
name: long-running-jobs
description: Run a job that outlives its worker - a journal that survives a kill, a restart that finishes once, a refusal for a result that arrives after its deadline, and a keeper that reports the windows it missed. Use when a worker may be killed mid-job, when a job takes longer than one process should be trusted to live, or when a missed schedule must be visible rather than silently absent.
---

# long-running-jobs

A job that takes minutes is a job whose worker will be killed: by a deploy, an OOM
kill, a machine going away. Two things then have to be true, and neither is free.
The restart must not do the work twice, and the record of what happened must not be
the word of a process that died.

[`longjob.py`](../../longjob.py) is the journal and the runner. The journal is
append-only, one JSON object per line, written with `O_APPEND` and `fsync` on every
entry, so a record exists only once it is on disk. A completion is keyed by the job
id and written under an exclusive lock file: a second runner records `ignored`
instead of a second completion, and the entry stays in the journal where a reader
can see it.

`realm` below means [`bin/realm`](../../bin/realm) in this repository: put `bin/` on
`PATH` (`export PATH="$PWD/bin:$PATH"` from the repository root), or call it by path.

## Pinned reference

- [`longjob.py`](../../longjob.py) — `Journal`, `run`, and the `run`/`status`/`show`
  subcommands; exercised by [`test_longjob.py`](../../test_longjob.py), which kills a
  real child process and restarts it.
- [`keeper.py`](../../keeper.py) — due window, missed windows, and the decision the
  keeper records; exercised by [`test_keeper.py`](../../test_keeper.py).
- The realm side is [`realm/jobs`](../../realm/jobs): a fulfil past the deadline is
  refused by the state machine, and expiry is a separate call because a refusal
  reverts the transaction that produced it.
- Criteria: `JOB_CRITERIA.md` J1–J20, and the `realm-job` group in `eval/criteria.json`.

## Working example

Kill a worker mid-job, restart it, and watch it finish once:

```sh
sh examples/resume-after-kill.sh
```

Observed (exit 0):

```text
job=7 claimed pid=…
job=7 killed after step 2
first run exit: 137
job=7 resuming after step 2
job=7 result=complete steps=4 completions=1
job=7 state=complete steps=4 completions=1
job=7 result=already-complete completions=1
```

Three properties are in those lines, and each has a test behind it: the restart
resumed at step 3 rather than starting over, the job carries exactly one completion,
and the third run is recorded as `already-complete` instead of completing twice.

## Failing example

A result that arrives after its deadline is refused, and the refusal is what the
journal holds:

```sh
sh examples/late-result-refused.sh
```

Observed (exit 1):

```text
job=9 claimed pid=…
job=9 result=refused reason=deadline passed
```

The steps it did run are in the journal, because they happened. What is absent is a
completion, which is the only entry a settlement may look for. A late result that
read `complete` would be the same lie as a crashed verifier reading as a verdict.

## What the keeper owes you

[`keeper.py`](../../keeper.py) answers two questions instead of one. The easy
question is whether the due window already has a job — `skip` if it does. The one
that costs money is which windows went by with nothing in them: pass `--since` with
the last time the keeper ran and every empty window between then and now is printed
as `missed_window=<id>` and counted in `missed=`.

```sh
python3 keeper.py --interval 60 --now 1797334680 --since 1797334500
```

Observed (exit 0):

```text
due=29955578 action=request missed=3
missed_window=29955575 nothing was submitted for it
missed_window=29955576 nothing was submitted for it
missed_window=29955577 nothing was submitted for it
submit window=29955578
```

A gap that is only missing from a log is a gap nobody can price. The keeper's own
decision is appended to a journal when `--journal` is given, so a restarted keeper
can read what it already did rather than infer it.

## What this does not prove

That the job is correct, or that its worker is trustworthy. The journal proves what
was recorded, by whom, and in what order; it does not prove the work itself was good.
Nothing here is replicated: a journal on one disk is one disk, and the completion
lock is a local file, not a distributed lease — two machines running the same job
against separate disks will both complete it. Nothing here holds custody of money;
the payout realm is the only thing that moves a balance, and it does so on chain.
