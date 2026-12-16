---
name: realm-eval
description: Grade your own realm project against a rubric you wrote before the work, where a criterion passes only if a check leaves a read behind it. Use when you need an honest score rather than a demo, when you are about to claim something works, or when a reviewer asks how a number was produced.
---

# realm-eval

`realm eval` is the command this toolkit uses on itself, handed to you. It runs
`eval/criteria.json` — groups with weights, criteria with a check and a read — and
writes a record carrying the source digest, the toolchain pin, and every verdict.
The rules are enforced in code, not printed as advice:

1. **Criteria before code.** A criterion states what will be true before the work is
   done, so the work cannot redefine it.
2. **No pass without a read.** A criterion passes only when its check exits 0 and
   leaves a non-empty read. The read is truncated before each check, so a pass
   cannot be inherited from an earlier run.
3. **A failure is never adjudicated away.** The runner reports arithmetic.
4. **A number travels with its state.** The score prints with the source digest on
   the same line.

`realm` below means [`bin/realm`](../../bin/realm): put `bin/` on `PATH`
(`export PATH="$PWD/bin:$PATH"` from the repository root).

## Pinned reference

- [`realm/evalharness.py`](../../realm/evalharness.py) — the runner: rubric loading and
  validation, the read rule, the score, the record.
- [`EVAL_CRITERIA.md`](../../EVAL_CRITERIA.md) — what the command must do, written before it
  did it. Clause E2 is the read rule, L1 is the anti-trap clause, L4 separates `blocked`
  and `needs-human` from `fail`.
- [`test_toolkit.py`](../../test_toolkit.py) `EvalHarnessTests` — the rules as tests,
  including that a silent check cannot pass and that a scaffolded project scores zero.

`realm eval init` writes a working rubric; `realm eval run [dir]` — or bare `realm eval`
in the project — runs it; `--strict` also exits 1 when a criterion is `needs-human`.

## Working example

[`examples/earns-a-point.sh`](examples/earns-a-point.sh) writes the smallest rubric that can
pass: one group, one criterion, and a check that prints what it saw.

```sh
sh skills/realm-eval/examples/earns-a-point.sh
```

Observed (exit 0):

```text
  behaviour    100.00/100.00
  B1   pass         exit 0    The realm's own tests pass
100.00/100 at source unversioned · 1 pass, 0 fail, 0 blocked, 0 needs-human
```

`unversioned` is the source state: the rubric ran in a temporary directory that is not a
git repository. Inside a repository the same line carries the commit and `(dirty)` when the
tree has changes.

## Failing example

[`examples/silent-check.sh`](examples/silent-check.sh) asks the same question with a check
that proves its point by exit code alone: `true` exits 0 and prints nothing. There is no
read, so there is no pass.

```sh
sh skills/realm-eval/examples/silent-check.sh
```

Observed (exit 1):

```text
  behaviour    0.00/100.00
  B1   fail         exit 0    The realm's own tests pass
0.00/100 at source unversioned · 0 pass, 1 fail, 0 blocked, 0 needs-human
the check exited 0 and wrote nothing: no pass without a read
```

This is the failure mode the rule exists for: `test -f`, `grep -q` and `[ -s … ]` all look
like checks and none of them can earn a point. Make the check print what it saw.

## The rubric's shape

```json
{
  "version": 1,
  "groups": [{"id": "behaviour", "title": "Behaviour from the entry point", "weight": 40}],
  "criteria": [
    {"id": "B1", "group": "behaviour", "title": "…",
     "check": "realm test", "read": "reads/B1.txt", "note": "why this is the check"}
  ]
}
```

Group weights total 100 and each group's weight is divided evenly among its criteria, so a
criterion is worth `group.weight / criteria in that group`. Read paths are relative to
`eval/` and must resolve under `eval/reads/` — a path that escapes is refused before anything
runs. A criterion with `"check": null` is `needs-human`, is reported separately, and scores
nothing: to make it count, replace it with a check that records a person's answer.

## What this does not prove

That the criteria are the right ones. A rubric is worth what its criteria are worth, and no
runner can tell a good criterion from a convenient one — a rubric of six `echo ok` checks
scores 100.00 honestly. It also proves nothing about the chain: a check that reads state is
only as good as the node it read, and a check that needs a node records `blocked` when the
node is missing rather than pretending the application failed.
