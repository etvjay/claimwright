---
name: realm-jobs
description: Add a job to a realm, or review one, when work is requested by one address and fulfilled by a named other one. Use when a realm needs a terminal state, an authorized fulfiller, a duplicate-key refusal, or a status view a stranger can read.
---

# realm-jobs

A job in a realm is four things and nothing more: a key the requester chooses, an
address allowed to fulfil it, a terminal state, and a view. Gno gives the realm
synchronous calls and permanent state; the job's job is to make *who may answer*
and *whether it already happened* explicit enough that a stranger can check both.

`realm` below means [`bin/realm`](../../bin/realm): put `bin/` on `PATH`
(`export PATH="$PWD/bin:$PATH"` from the repository root).

## Pinned reference

- [`realm/templates/agreement/agreement.gno`](../../realm/templates/agreement/agreement.gno) —
  `Request` (`cross(cur)` called, key length checked, duplicate key refused with `window
  already requested`, fulfiller address validated, deadline bounded), `Fulfill` (caller must
  equal the named fulfiller, state must be `pending`, deadline checked against
  `runtime.ChainHeight()`, observation bounds, answer length), `Render` (one job by id, or the
  latest).
- [`realm/templates/agreement/agreement_test.gno`](../../realm/templates/agreement/agreement_test.gno) —
  the lifecycle as a test: acceptance by the fulfiller, an unauthorized fulfiller aborting,
  rejection above the limit, a duplicate key aborting, a delegated report waiting for consent,
  and a contest that restores, overturns or times out.
- [`gno_tests.py`](../../gno_tests.py) — runs `gno test` in every shipped realm package.
- [`PATTERNS_CRITERIA.md`](../../PATTERNS_CRITERIA.md) P3–P4 and [`EVIDENCE_CRITERIA.md`](../../EVIDENCE_CRITERIA.md)
  for the status and expiry rules the toolkit grades.

## Working example

[`examples/authorized-fulfiller.sh`](examples/authorized-fulfiller.sh) scaffolds the starter
project and runs its four gates. The unit gate is the lifecycle test; the chain gate drives
the same realm on a disposable node.

```sh
sh skills/realm-jobs/examples/authorized-fulfiller.sh
```

Observed (exit 0), with timings stripped:

```text
GATE format  PASS
GATE lint    PASS
GATE unit    PASS
GATE chain   PASS
GATES 4/4
```

## Failing example

[`examples/authority-removed.sh`](examples/authority-removed.sh) takes the same project and
turns the fulfiller check into dead code. It compiles, the happy path still works, and the
suite fails on the cases that assert who may act:

```sh
sh skills/realm-jobs/examples/authority-removed.sh
```

Observed (exit 1):

```text
the fulfiller check is now dead code:
patched: if caller == job.Fulfiller && false {
GATE format  PASS
GATE lint    PASS
GATE unit    FAIL
GATES 2/4
TestLifecycle
TestDelegationReportsWithoutDeciding
TestDelegationRefusals
```

The unit gate is the only one that notices. That is the argument for keeping a negative case
next to every positive one: a realm without it looks finished. Three cases fail here rather than
one because the same guard decides both who may report and whether a report decides or waits for
consent: a caller who is not the named fulfiller and holds no grant must be refused, and a delegate
must not decide alone.

## The shape that matters

```go
func Fulfill(cur realm, id int, observed int, answer string) {
	caller := requireUserCall(cur)          // the transaction signer, not a package
	index := indexOf(id)                    // panics on an unknown id
	job := jobs[index]
	delegated := false
	if caller != job.Fulfiller {            // the authority check
		if !job.Delegated || job.Delegation.Subject != caller {
			panic("unauthorized fulfiller")
		}
		delegated = true
	}
	if job.State != "pending" {             // replay protection
		panic("request is not pending")
	}
	…                                       // a delegate's report waits for the countersigners
}
```

Three decisions are the application's, not the pattern's: whether a job can be reopened, who
may cancel or extend a deadline, and what happens when the deadline passes with the work
undone. The starter picks "no, nobody, nothing" and says so.

## What this does not prove

That the fulfiller is honest, that the observation is true, or that the deadline is the right
one. `cur.Previous()` proves which key signed the transaction and nothing else: an authorized
relay is authorized, not attested. A job whose value comes from outside the chain inherits
every question about that source, and the realm can only record what it was told.
