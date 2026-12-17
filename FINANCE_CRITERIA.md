# Financial systems criteria (Phase 4, Track D)

Scope: the financial primitives named in `PRODUCT.md` §1 ("Application systems") and
`MILESTONES.md` Phase 4 Track D. Local chain only, disposable test assets, no custody, no real
value, no deployment. `*_CRITERIA.md` for the realm, worker, evidence, composition and agent work
stay as they are: this adds a financial layer over the same primitives and weakens no guard.

The demand gate in MILESTONES Phase 4 was waived by the owner on 2026-12-16 (ledger D14). That
changes what is built, not what is claimed: nothing here is evidence that anyone wants it, and no
item below permits a production-readiness claim.

**Process note, recorded rather than hidden.** Section A was written *after* the first
implementation of the ledger (`finance_ledger/ledger.gno` and its tests), which is the wrong
order and breaks the convention this repository states. The tests were written with the code, so
A describes behaviour that exists and is read; B–F are written before their code, which is the
rule. The defect is logged in the publication record so the next slice does not repeat it.

## A. Ledger primitive

- **A1.** Every balance equals the sum of the entries recorded for that account. `Audit()`
  recomputes every balance from the append-only journal, refuses to agree with a balance that has
  drifted, and returns the number of entries it walked.
- **A2.** The journal is append-only: a posting is never edited or removed. A correction is
  another entry, and the earlier entry stays readable. No exported function mutates an entry.
- **A3.** A posting applied twice does not post twice: every posting carries a key, a reused key
  is refused with `duplicate key`, and the journal length is unchanged after the refusal.
- **A4.** A transfer between two accounted accounts is atomic: both legs are recorded or neither
  is. A refused transfer leaves both balances and the journal length unchanged.
- **A5.** A balance may not go below zero. A withdrawal or transfer larger than the balance is
  refused with `insufficient balance`.
- **A6.** Only the controller of an account may move its balance, and authority comes from
  `cur.Previous().Address()`, never from a name, a parameter, or a header. A stranger's deposit,
  withdrawal or transfer is refused with `caller does not control the account`.
- **A7.** An account name is printable ASCII, at most 48 characters, and opening an account that
  another address controls is refused with `account is controlled by another address`.
- **A8.** `Render` writes a markdown table, so a memo or key that could forge a row is refused
  (`memo not allowed`, `posting key not allowed`): no pipe, no control byte, no newline.
- **A9.** The whole surface is proven by named `gno test` runs: the invariant, the duplicate key,
  the refused transfer, the refused withdrawal, the foreign caller, the render, and the forged
  memo, each asserting the refusal message and that state did not move.

## B. Idempotent payouts

- **B1.** A payment request is a job: a named payee, an amount, an idempotency key, a deadline,
  and a terminal state. A repeat of the same request is refused or returns the same job; it never
  pays twice.
- **B2.** A double submission of the same payment produces exactly one settlement: the ledger
  journal holds one pair of legs, and the second submission is visible as a refusal rather than a
  second payment.
- **B3.** A payment after its deadline is refused and the state says expired, not paid.
- **B4.** A payout by an address that is not the authorized payer is refused, and the refusal
  names the missing authority rather than a generic abort.
- **B5.** The reconciliation query answers, for one payment, which journal entries settled it, and
  for the ledger, whether every settled payment appears exactly once.

## C. Escrow and milestone settlement

- **C1.** Funds committed to an escrow account are not withdrawable by the payer until release,
  refund, or timeout, and the account view shows which of those is pending.
- **C2.** Release requires evidence that matches the milestone: a digest or reference recorded at
  commitment, checked against what the releaser submits. Evidence that does not match is refused.
- **C3.** A dispute opens a state in which neither release nor reclaim succeeds without the
  appointed reviewer, and the reviewer's decision is recorded as an entry, not as a flag.
- **C4.** A timeout path exists and is testable: after the deadline, reclaim succeeds without the
  reviewer, and a late release is refused.
- **C5.** Every escrow operation appears in the audit view with the actor, the amount, and the
  journal entry that recorded it.

## D. Treasury operations

- **D1.** A Capsule may propose a transfer; a proposal is not a payment and moves no funds.
- **D2.** A human approver or an explicit policy grants the proposal; the approval records who or
  which rule approved it, and the spending it authorizes.
- **D3.** Only after approval does the realm settle, and the settlement names the approval that
  authorized it. A settlement without an approval is refused.
- **D4.** A budget limit is enforced: a proposal that would exceed the declared limit is refused
  before any approval is sought, and the refusal names the limit.
- **D5.** Revocation works: an approval revoked before settlement cannot be used, and the
  revocation is visible in the audit view.
- **D6.** The audit view shows propose, approve, revoke, settle and refuse in order, with actors,
  and is derived from the journal rather than from a separate summary that could drift.

## E. Failure battery and skill

- **E1.** A failure battery runs each of these against a local chain and asserts the refusal, not
  the absence of a crash: double spend, replay of a settled payment, late evidence, unauthorized
  approver, operations while paused, and a transfer to the same account.
- **E2.** The battery prints `FINANCE n/n` and every case carries the entry or refusal that
  settled it.
- **E3.** A `financial-invariants` skill ships with the battery as its reference: one working
  example and one failing example, both runnable, with the command and output that settle them.
- **E4.** The skill states what the primitives do not prove: a journal entry is a record, not an
  external fact; a balance proves the ledger is consistent with itself; no item here shows that
  money exists, that a counterparty is solvent, or that a transfer settled outside this chain.

## F. Safety gates

- **F1.** Local and disposable test assets only. No mainnet key, no custody, no real value, and
  no claim that any financial template is safe to deploy.
- **F2.** A worker never holds custody: the running process may propose, and may not sign a
  settlement that moves funds.
- **F3.** Every financial claim carries its limit next to it, and no document in this repository
  describes a financial primitive as production-ready or audited.
- **F4.** An independent security review is a hard gate before any real-value use, and its absence
  is stated wherever these primitives are described.

## How this will be graded

Sections B–F are not implemented yet. When each section lands, it enters the rubric the same way
the toolkit did: a `finance` group in `eval/criteria.json`, a gate in `verify.py` whose count
updates `REBUILD_CRITERIA.md` RB3 by dated amendment, and one collected read per item. Section A is
implemented, read by named `gno test` runs, and now graded: a `finance` group of seven criteria
(L1–L7) reads `eval/reads/ledger.txt`, which `collect.py` records from `gno test -v` in
`finance_ledger/`. `gno_tests.py` also runs that module inside the existing `realm-test` gate, so
the gate count a reader was given does not change.

**Dated amendment, 2026-12-16 (ledger D15).** Adding a seventh group means re-weighting six that
already summed to 100: state 22→20, behaviour 18→16, rebuild 18→16, claims 14→12, toolkit 10→8,
finance 10. The total stays out of 100, so `100.00` in an earlier report still means the same
thing; what changes is how much of it each group can earn.

- **F5.** A capsule may propose a payment and may not approve or settle one. `ProposeFromCapsule`
  records the manifest digest and the envelope digest on the proposal, lands it in `proposed`,
  moves nothing, refuses a digest that is not `sha256:` followed by 64 hex characters, and refuses
  an envelope that already proposed a payment. The signer stays the accountable party.
- **F6.** The model policy digest is deliberately not recorded on chain: the realm cannot check it,
  and asserting it would claim a guarantee the chain does not have. `realm verify` prints it beside
  the two digests that are recorded, and says which is which.

Amended 2026-12-17: section B gained the capsule proposal (ledger D35), because the owner chose the
manifest-and-envelope binding and left the policy off chain. `ProposeFromCapsule` is graded by FB6
and FB7 in the ledger read, which is the same read section A already used; no gate count changed,
and the two clauses above are what those criteria check.
