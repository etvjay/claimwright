# Evaluation harness

Grades this lab against the criteria documents committed alongside it. The runner is
`crew-systems/eval-starter/run.mjs`, copied here unmodified: Node standard library only, no
install step.

```sh
cd eval
python3 collect.py               # writes reads/*.txt and artefact.txt for HEAD
python3 collect.py --rebuild     # also proves a clean clone reaches GATES 6/6
node run.mjs --strict            # report.json and report.md beside the criteria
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

Five groups sum to 100: `state` 25, `behaviour` 20, `worker` 20, `rebuild` 20, `claims` 15.
Inside a group a criterion's weight is relative to the rest of that group; the runner prints
the arithmetic as a formula. `blocked` and `fail` both cost their weight, and there is no
scoring of partial credit inside a criterion.

## The committed reads are one run, not a permanent pass

`reads/`, `report.json`, `report.md` and `artefact.txt` in the repository are the record of the
run named in the report. They are pinned to that commit on purpose: running `node run.mjs` at a
later commit reports every collected read as stale until `python3 collect.py` is run again. A
score is a measurement of a moment, and the harness is built so that it cannot quietly be
carried forward.

