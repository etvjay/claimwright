# Evaluation harness

Grades this lab against the criteria documents committed alongside it. The runner is `run.py`,
this repository's own: Python standard library only, no install step, and no Node. It was written
after the same job was done by a copied module from a private, unlicensed repository — a copy whose
provenance could not travel with a public release. The report schema is unchanged; `tool` now reads
`realm-eval`.

```sh
cd eval
python3 collect.py               # writes reads/*.txt and artefact.txt for HEAD
python3 collect.py --rebuild     # also proves a clean clone reaches GATES 6/6
python3 run.py --strict          # report.json and report.md beside the criteria
```

## The rule this enforces

A criterion may only pass if it carries the read that settled it. `read.sh` refuses a read
collected at another commit, so a stale run cannot pass. `code.sh` prints the line it found
in the artefact. `absent.sh` prints the count that justifies a claim of absence. A check that
throws, times out or exits 3 is `blocked`, never a pass, and a `fail` cannot be adjudicated:
`adjudications.json` may only move `needs-human` or `blocked`, and only with a read and a
reason.

If `setup.py --check` fails, the health gate makes the whole run void: an unprovisioned
machine cannot grade this, and an unhealthy run must not be averaged into a score.

## What the artefact hash names

`artefact.txt` records `artefact_sha256` = `sha256(git ls-tree -r HEAD -- . ":(exclude)eval")` —
git's own listing of every tracked path and blob at the commit under test, with the harness
excluded. The instrument is not the product: if the harness were inside the digest, committing
the record would move the digest and invalidate the record it just wrote. `eval/artefact.sh`
recomputes the product digest, so the score names bytes that can be re-derived by anyone with
the repository, and a change to a graded file breaks it.

## Weighting

Six groups sum to 100: `state` 22, `behaviour` 18, `worker` 18, `rebuild` 18, `claims` 14,
`toolkit` 10. Inside a group a criterion's weight is relative to the rest of that group; the
runner prints the arithmetic as a formula. `blocked` and `fail` both cost their weight, and there
is no scoring of partial credit inside a criterion.

The `toolkit` group is the newest, added 2026-12-16, and the other five were reduced
proportionally to make room. Before that date the Phase 2 toolkit was graded only by a manual
gate read under `evidence/toolkit-gate/`, which is git-ignored, so nothing in the score depended
on it. Scores recorded before 2026-12-16 were composed of five groups and are not directly
comparable with later ones.

## The 2026-12-16 regression block

The first 47 criteria scored 100.00 twice on a tree that a review then found 16 defects in
(`../reports` outside this repository: `2026-12-15-eval-and-review.md`). Eleven criteria were
added afterwards — ST14–ST17, BE10, WK12–WK15, RB7, CL9 — and they are labelled in
`criteria.json` as written after the fixes they pin. They earn no credit for work already done:
their purpose is that the same defect cannot come back without the score falling.

Two readers came with them. `pkgtest.sh <package> <TestName>` runs one package's own Gno tests
and requires a named test to pass, so a rule both the battery and the package hold is checked
where it is owned. `amendments.py` reads every `*_CRITERIA.md` and requires each amendment to
carry a date and at least 80 characters of explanation, because a clause quietly rewritten to
match the code is how a promise stops meaning anything.

`regression-at-4758bf2.txt` is the evidence for that block, and it is two experiments rather
than one. First, the eleven checks were run against the tree the review graded (a git worktree
at `1774260`, whose `reads/` are the collected run at `4758bf2`): nine fail, and the two that
pass cover a defect already fixed at that commit and a documentation practice that already held.
Second, three of the fixes were reverted one at a time in a scratch copy of HEAD and the checks
rerun, because a check that only fails when a test file is missing proves nothing about
behaviour. That second experiment found that the first version of the trim check passed on a
mutated scheduler: it asserted skip against the first key of a pasted list, which matches with
or without the trim. The test now puts the window second and leads with a space, and it fails on
the mutated copy.

## The committed reads are one run, not a permanent pass

`reads/`, `report.json`, `report.md` and `artefact.txt` in the repository are the record of the
run named in the report. They are pinned to that commit on purpose: running `python3 run.py` at a
later commit reports every collected read as stale until `python3 collect.py` is run again. A
score is a measurement of a moment, and the harness is built so that it cannot quietly be
carried forward.

