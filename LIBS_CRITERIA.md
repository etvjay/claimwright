# Library criteria — M9's application-system libraries

M9 asks for libraries for **grants, approvals, scheduled transitions, disputes and evidence-backed
decisions**, with the five patterns rebuilt on the registry and those libraries, each still reaching
`GATES 4/4`, and each library graded by a criterion that names its refusal.

Written before the libraries exist, which is the convention this repository follows and the one M8
did not: [REALM_AI_CRITERIA.md](REALM_AI_CRITERIA.md) says so in its own header.

**The rule for every library below:** the library is not "the code that lets you do X". It is the code
that makes a specific, named thing impossible, and the criterion reads the refusal, not the feature.

---

## L1 — `libs/grants`: authority that expires and can be taken back

- **Statement.** A grant names a subject, a scope, a granter and an expiry height. `Consume(height)`
  works inside that window and refuses outside it; `Revoke` refuses a second call and makes every
  later consumption refuse.
- **Refusal to read.** `grant expired at height N` and `grant was revoked at height N`, both with the
  height that decided, because a refusal without a number cannot be audited.
- **Why it is a library and not a pattern.** Every one of the five patterns needs "who may do this,
  until when". Writing it five times is how five patterns drift apart.

## L2 — `libs/approvals`: n-of-m, revocable, and no self-approval

- **Statement.** A proposal needs `threshold` distinct approvals from a named set. An approver may
  revoke before execution; revocation drops the count and the proposal stops being executable.
  The proposer cannot approve their own proposal unless the set names them an approver explicitly.
- **Refusal to read.** `need N approvals, have M`, `caller already approved`, `proposer may not
  self-approve`, `approval was revoked`.
- **Bound.** Approval is not authority: a library call never moves value, it only answers "may this
  execute now" for something else that does.

## L3 — `libs/schedule`: a transition that fires once, at a height, or not at all

- **Statement.** A scheduled transition stores `due height` and a key. `Due(height)` returns true at or
  after the height; `Fire(height)` executes once and refuses a second call; `Missed(height)` reports
  how many windows passed unfired rather than pretending the schedule held.
- **Refusal to read.** `already fired at height N`, `not due until height N`, and a miss count that is
  a number, never a boolean.
- **Origin.** The keeper's window arithmetic (`keeper.py`) is the model: a missed window is a fact to
  report, not an error to swallow.

## L4 — `libs/disputes`: a dispute is a state with one adjudicator and a deadline

- **Statement.** Opening a dispute records the opener, the reason digest and a deadline height. Only
  the recorded adjudicator may resolve it, only before the deadline; after the deadline anyone may
  close it unresolved, and the closure records that nobody decided.
- **Refusal to read.** `caller is not the adjudicator`, `deadline passed at height N`, `dispute is
  already resolved`, and an outcome named `undecided` rather than an empty string.
- **Why "undecided" is a value.** A timeout that silently becomes "rejected" is a decision nobody
  made, and the whole point of the library is that nobody made it.

## L5 — `libs/evidence`: a claim binds to the digest it read

- **Statement.** `Bind(claim, digest, citations)` stores the claim with the digest and a citation
  count; `Check(claim, digest)` returns the stored claim only when the digest matches, and refuses
  when it does not or when the claim was never bound. A claim with zero citations may be stored and
  may never satisfy `Check` for a *decision* claim.
- **Refusal to read.** `claim was bound to sha256:…, not sha256:…`, `claim was never bound`, and
  `a decision claim needs at least one citation`.
- **Origin.** The evidence realm's `ModelDecision`/`Independent` rule and M7's citation rule for
  bindings, lifted out so the patterns can share it instead of re-deriving it.

---

## Where each criterion lives

L1–L5 above are the design statements. In `eval/criteria.json` they are **LB1–LB5**, in a `libs` group
at weight 8 funded from the seven groups that already existed (ledger D30), and each one reads
`reads/libs.txt` — the verbose `gno test` output for the five packages, collected by `eval/libs.sh` —
so the criterion carries the test that settles it rather than a package-level PASS.

---

## The five patterns, rebuilt

Each pattern keeps its own rule; what changes is where the mechanism comes from.

| Pattern | Uses | What it stops writing by hand |
|---|---|---|
| `agreement` | L5 evidence, L4 disputes | its own digest check and its own dispute state |
| `milestone-payout` | L1 grants, L2 approvals, L5 evidence | per-milestone permission bookkeeping |
| `treasury` | L2 approvals, L3 schedule | the approval count and the proposal expiry |
| `attestation` | L5 evidence, L1 grants | its own "is this digest the one" logic |
| `dispute` | L4 disputes, L1 grants | the adjudicator's authority and its expiry |

**The rebuild condition:** each pattern still reaches `GATES 4/4`, and its own criteria keep passing
unchanged — a pattern that needs its criteria edited to pass the rebuild has changed behaviour, and
that is a decision, not a refactor.

---

## What these criteria deliberately do not claim

- No library is on chain yet, and none is audited. They are Gno packages graded by `gno test` and by
  the four gates, nothing more.
- No library enforces anything about *value*: L2 answers a question, and the pattern that asks it
  still moves the money under the rules the realm already has.
- No library version is promised. A pattern pins the import path it uses; a change to a library is a
  change to every pattern's grade, and the gate is what notices.
