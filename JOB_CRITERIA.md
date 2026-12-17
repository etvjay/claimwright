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

A `realm-job` group of roughly ten criteria, weighted 10, taken proportionally from the existing
seven groups the way the finance group was (`D15`), so the total stays out of 100 and earlier
reports keep their meaning. J18 is graded by the criteria that already exist: if the extraction
changes behaviour, they fail without anyone editing them. J1–J17 and J19–J20 are new criteria over
the registry's own read; the refusing cases are graded by their message, not by the absence of a
crash.

## Amendment, 2026-12-17: what the spike changed

Nothing here was built; this records what was learned before it is, because two of the paragraphs
above are now wrong.

**J1 is amended.** A package cannot read `cur`: realm context is minted by a realm, and a function
outside one cannot call `cur.Previous()`. So the registry takes the requester as an argument, and
the obligation moves to the calling realm — establish it from `cur`, never from a caller-supplied
argument. J6's authority still holds, and the check now happens in the realm that passes it.

**The state machine works as a package.** A spike (`p/`-style package holding a `Registry` value in
a realm variable) showed both things that mattered: state written in one transaction is read back in
the next, and a refusal keeps its exact message across the boundary, so `revive`-based assertions
survive. It also settled an ordering question the criteria left open: authority is checked before
state, so the same refusal comes back whether the job is pending, accepted or canceled, and a
stranger learns nothing by probing. J16 is that decision, and it is graded.

**Delivery is blocked on module layout, not on design.** Importing the registry into
`evidence_gateway` requires it to resolve locally, and v1.8.1 resolves local modules only through a
`gnowork.toml`. A workspace at the repository root makes `gnodev` detect that root and walk into the
vendored gno source under `.tools/`, where it panics on example packages before the node is ready:
with the workspace file the chain gates fail, without it they pass. A nested package inside the
evidence module hits the other side of the same limit — `gno test` resolves one directory, and the
import is not resolved locally at all, so it goes to the network and fails.

Two ways forward, both infrastructure rather than product:

- **Move the toolchain out of the repository** (the default `$REALM_HOME`, not `.tools/`) and keep
  the workspace. Cleanest reuse: one registry, many realms. Touches `setup.py`, `verify.py`, the CI
  cache and the rebuild stage.
- **Keep the registry inside the consuming module** and check for drift where a second realm adopts
  it. No workspace, no toolchain move, and reuse becomes copy-plus-verification, which is honest but
  is not what J20 claims.

Until one is chosen, `evidence_gateway` is untouched and all 80 criteria still pass, which is the
one thing the milestone could not afford to break.

