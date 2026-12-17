# Job registry criteria (M2)

Scope: the reusable job registry named in `PRODUCT.md` §1 ("Job registry") and §3, extracted from
`evidence_gateway/evidence.gno` where it currently lives. Written before the extraction, because the
extraction's risk is that it changes behaviour nobody meant to change.

**The milestone gate is not in this document.** It is: every one of the 80 existing criteria passes
with its needles untouched, including the 39 state and 25 behaviour criteria that grade
`evidence_gateway`'s own entry points. If the extraction forces an existing needle to change, either
the extraction is wrong or that criterion was describing an accident — and that has to be decided
before the code moves, not after.

The registry owns the **state machine**. It does not own a domain: sources, digests, prompts,
citations and answers stay in the realm that has them, which stores its own payload against the id
the registry returns.

## A. Request and identity

- **J1.** `Request` records the caller as requester and returns a new job id. The requester address
  comes from `cur.Previous()`, never from an argument.
- **J2.** A job carries a named fulfiller and a deadline in blocks, both fixed at request time. A
  job whose deadline is not in the future is refused.
- **J3.** `RequestFromRealm` creates a job owned by a realm rather than a user, and the status view
  distinguishes the two kinds. The distinction is recorded, not inferred later.
- **J4.** The idempotency key is scoped to the requester. Repeating a request with the same key
  returns the existing job id and creates no second job; reusing a key for different arguments is
  refused with a message naming the key, not silently accepted.
- **J5.** A request names exactly one fulfiller. An unknown or empty fulfiller is refused at
  request time rather than at fulfil time, so a job that cannot complete is not created.

## B. Fulfilment

- **J6.** Only the named fulfiller may fulfil, and a call from any other address is refused with a
  message naming the authority (`unauthorized fulfiller`). A relaying realm does not inherit the
  user's authority.
- **J7.** A job may be fulfilled once. A second fulfil of the same id is refused (`already
  fulfilled`) and leaves state unchanged.
- **J8.** A fulfil after the deadline is refused (`deadline passed`) and does not move the job to
  accepted.
- **J9.** A fulfil against a job that was canceled or expired is refused (`job is not pending`),
  with the actual state named.
- **J10.** The registry stores an opaque payload digest on fulfilment and returns it in the status
  view. It does not interpret the payload: validating it is the calling realm's job, and a registry
  that tried would be a registry with a domain.

## C. Cancel, expiry, and terminal states

- **J11.** `Cancel` is requester-only and refused on a job that is not pending; the refusal names
  the current state.
- **J12.** `Expire` moves a pending job whose deadline has passed to expired, and is refused before
  the deadline (`deadline not reached`). Anyone may call it, because expiry is a fact about the
  chain rather than an authority.
- **J13.** Accepted, canceled and expired are terminal: no transition leaves them, and every
  mutation on a terminal job is a refusal rather than a silent no-op.
- **J14.** The ledger of transitions is observable: for one job, the status view shows the state,
  the requester, the fulfiller, the deadline and the payload digest, in a form a reader can quote.

## D. Queries

- **J15.** `Status(id)` returns a typed value, not a formatted string, so a caller realm can branch
  on state without parsing text.
- **J16.** The rendered view answers both `Render("")` (the latest job) and `Render("<id>")` (one
  job), and an unknown id reads as not found rather than as an empty job.
- **J17.** Rendering escapes what it prints: no field taken from a caller can forge a line or a
  key=value pair in the view. The evidence realm was attacked this way once; the registry inherits
  the defence rather than reinventing it.

## E. Adoption

- **J18.** `evidence_gateway/evidence.gno` keeps its public entry points exactly
  (`Request(cur, key, sources, fulfiller, deadlineBlocks)`, `RequestFromRealm`, `Fulfill` with its
  full argument list, `Cancel`, `Expire`, `Status`, `Render`), and all 80 existing criteria pass
  unchanged after it delegates to the registry.
- **J19.** The registry module has its own `gno test` suite, run by the existing `realm-test` gate
  (added to `gno_tests.py`'s package list, so the gate count a reader was given does not change),
  and its own collected read.
- **J20.** Nothing in the registry knows what an evidence job, a payment or an agent task is. A
  grep of the module for domain nouns (source, digest semantics, citation, amount, model) finds
  only generic names, because a registry that learns one domain cannot serve the next.

## How this will be graded

*(The weights below are the rubric as it stood on the day this was written. The current weights live
in `eval/criteria.json`, and the runner prints them as arithmetic; a reader comparing the two should
trust the file.)*

Graded, as of 2026-12-17, by a `realm-job` group of nine criteria (RJ1–RJ9) worth 10, whose points
came from the seven groups that already existed so the total stays out of 100: state 18, behaviour
14, worker 16, rebuild 15, claims 11, toolkit 7, finance 9. A cloner's score therefore moves from
99.48 to **99.52** (11 × 22/23 in a claims group now worth 11), and reports written before this
date show different group weights.

RJ1–RJ7 are the state machine's own tests, read from a collected `jobs` run rather than from the
evidence realm's read. RJ8 is J18: `evidence_gateway` imports the registry and its existing suite —
including the lifecycle and forged-source cases — still passes. RJ9 is J20, and it greps the
module's code with comments stripped, because the module's own prose names the domains it refuses
to know.

## Amendments, 2026-12-17

**J1 amended.** A package cannot read `cur`: realm context is minted by a realm, and a function
outside one cannot call `cur.Previous()`. The registry takes the requester as an argument, and the
obligation moves to the calling realm — establish it from `cur`, never from a caller-supplied
argument.

**J7 and J9 amended, and J10 extended.** A repeat fulfil and a fulfil of a canceled or expired job
both refuse with `job is not pending`. The earlier draft had a separate `already fulfilled`
message, which turned out to be a second name for the same fact: the state is not pending, and the
caller can read which state it is from the same record. More important, the fulfil now takes the
**caller's terminal word** (`Fulfill(id, caller, digest, height, outcome)`), because the evidence
realm ends a job `fulfilled` or `disputed` depending on whether the model agreed with itself, and a
registry that fixed the vocabulary `accepted` would have forced the realm to rename its states —
which its own criteria assert. The registry checks only that the outcome is non-empty and not
pending. `evidence_gateway` keeps its messages (`request is not pending`, `unauthorized
fulfiller`, `deadline passed`) by checking the registry's record before asking it to move.

**J19 stands.** The registry is a module (`gno.land/p/realm-ai-lab/jobs`) with its own collected
read (`reads/jobs.txt`) and its own entry in the realm-test gate, which now reports
`PACKAGES 13/13` — eight of those are the registry and the seven realms built on it; the five
libraries added for M9 (grants, approvals, schedule, disputes, evidence) are the rest, and the newest of
them, `compose`, is M5's proof that a realm can ask another realm for work without borrowing the
signer's authority.

**M5 added five tests in `compose`, not five more registry refusals.** The registry's state machine
did not change for composition; what changed is who may ask. `compose.Start` is user-only, asks the
evidence realm on its own authority (`RequestFromRealm`, kind `realm`), and refuses a child whose
key is taken by returning the reason rather than raising it — a panic would revert the parent that
succeeded, and realm code has no `recover`. `evidence.KeyAvailable` exists for that one purpose and
writes nothing. A code realm calling `evidence.Request` or `evidence.Cancel` is refused with
`caller must be the transaction signer`, which is the boundary this milestone is about.

**Delivery, which was blocked, is unblocked.** The earlier note here said a workspace at the
repository root made `gnodev` panic before the node was ready. Two things were wrong with that
diagnosis and both are now fixed:

- The vendored toolchain lived at `.tools/` inside the repository, so the workspace scan reached
  the upstream source and its example packages. It now lives at
  `$REALM_HOME/toolchain/gno-v1.9.0`, outside the checkout, and `setup.py` is the single place
  that decides where — `realm/toolchain.py`, `gno_tests.py`, the collector, the workers and the
  container scripts all ask it rather than each holding a path.
- The realm template's `gnomod.toml` carries a `__PACKAGE__` placeholder for `realm new` to fill,
  and a workspace walks every `gnomod.toml` under its root, so `gnodev` validated the placeholder
  as a package path and panicked (`expected user package path for "MPUserProd" but got
  "__PACKAGE__"`). The template file is now `gnomod.toml.tmpl`; `realm new` writes it out as
  `gnomod.toml`, and a scaffolded project was checked to contain the rendered module path.

With those two fixed, `gnowork.toml` lists the modules, `evidence_gateway` imports the registry
without the network, all six gates pass on a chain with the new package deployed, and the local
grade is 100.00/100 across 89 criteria.
