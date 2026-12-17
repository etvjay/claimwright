# Application pattern criteria

Written 2026-12-16, before the code. The owner was asked which application to build around first
and answered that the catalogue should carry the candidates PRODUCT.md lists, not one of them:
"the 5 candidates and these ones too". So the deliverable is not a single application. It is a
catalogue in which each candidate is a real, runnable starter with its own clause, fixtures and
stated decisions.

Scope: `realm init` today scaffolds exactly one pattern, the agreement starter. This adds a
pattern catalogue to the Phase 2 toolkit: five patterns, each scaffoldable, each passing the same
four gates, and each naming the decisions it leaves to the application rather than pretending to
have made them.

## P. The catalogue

- **P1.** `bin/realm patterns` lists every pattern with its key, title and one-line purpose, and
  exits 0. `bin/realm patterns show <key>` prints that pattern's clause, threshold, roles, source
  shape and the decisions an application must still make. An unknown key exits 2 and names it.
- **P2.** The catalogue holds the five applications PRODUCT.md lists: time-boxed event or auction,
  evidence-backed milestone payout, treasury operations, public fact or risk dashboard, and
  research and review workflow. Adding a sixth is a one-entry change in `realm/patterns.py`, with
  no branch anywhere else.
- **P3.** `realm init <dir> --pattern <key>` scaffolds that pattern. The generated realm carries the
  pattern's clause and threshold as its own constants, the fixtures carry answers that agree with
  that clause, and the capsule purpose names that pattern. `realm init` without `--pattern` keeps
  scaffolding the agreement starter exactly as before, so every existing document stays true.
- **P4.** Every pattern's scaffold passes the starter's own four gates (`format`, `lint`, `unit`,
  `chain`) in a fresh directory: `PATTERNS 5/5`. A pattern that cannot pass its own tests is not in
  the catalogue.
- **P5.** Each pattern states, in its generated README and in `patterns show`, the decisions the
  application must make and the starter does not: who adjudicates, what happens on a dispute, which
  assets, who may withdraw, what is advisory, and so on. The starter's rule is deterministic and
  identical in shape across patterns — a measured value against a threshold — and the document
  says so rather than implying the pattern's full business logic ships.

## Q. Limits

- **Q1.** No pattern contributes a settlement, custody, or custody-like rule. The realm decides
  accept or reject and records it; moving value is out of scope for every pattern, as it is for the
  agreement starter.
- **Q2.** No pattern is described as production-ready or audited, and none implies attested
  execution: the worker is an authorized relay (Phase 0.5), which every generated README states.
- **Q3.** The catalogue does not claim that a pattern fits a business. It says what the starter
  does and what the application must decide; fit is the application's judgement.

## R. Gate

- **R1.** `bin/realm patterns` exits 0 and lists five keys; `patterns show` on each prints its
  clause and decisions; an unknown key exits 2.
- **R2.** Scaffolding all five patterns in fresh directories reaches `PATTERNS 5/5`, each with
  `GATES 4/4` recorded in the transcript.
- **R3.** `realm test` in the unparameterised starter still reaches `GATES 4/4`, so the default
  path is unchanged.

Amended 2026-12-17: the starter now ships three shared authorities (ledger D35), so P5's "what
happens on a dispute" is no longer entirely the application's decision. The template carries
`grants` (a named fulfiller delegates the act, with an expiry and a revocation), `approvals` (a
delegated report needs the countersigners the delegation named), and `disputes` (one contest per
decision, before a named adjudicator, inside a window, with `undecided` as its own outcome). P3's
"scaffolds that pattern" and P4's `PATTERNS 5/5` are unchanged; the generated README and
`patterns show` name the people as the application's decision and the mechanism as shipped.
