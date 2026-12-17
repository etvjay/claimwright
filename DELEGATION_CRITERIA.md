# Delegation, consent and contest criteria

Written 2026-12-17, before the code. The owner was asked whether to wire the three shared
authorities into a pattern and answered "for all, we should wire all 3".

The three libraries already existed and were used by nothing: `libs/grants` (authority that
expires), `libs/approvals` (n-of-m consent) and `libs/disputes` (a contest with an adjudicator, a
deadline and an `undecided` outcome). A library no pattern imports is a claim about reuse that the
repository cannot demonstrate. This wires them into the agreement starter, which is the pattern
every scaffold copies.

The design rule throughout: **the simple path does not move.** A job requested without delegation
and fulfilled by its named fulfiller decides in one transaction exactly as before, so every
existing document, test, scaffold and the on-chain instance on `onyx-1` stay true. Delegation is
opt-in, and the opt-in is what carries the two new authorities.

## D. Delegation (grants)

- **D1.** `Delegate(id, to, expiryBlocks, countersign, threshold)` is callable by the job's named
  fulfiller only, and only while the job is pending. It records a `grants` value whose scope is
  `fulfill:<id>`, whose granter is the caller and whose expiry is a height above the current one.
  The named fulfiller keeps deciding at once; a delegate never decides alone.
- **D2.** A delegate's `Fulfill` consumes the grant, so an expired or revoked grant refuses with
  the library's own sentence, naming the height that decided it, rather than a second copy of that
  rule written in the pattern.
- **D3.** A caller who is neither the named fulfiller nor an active delegate is still refused with
  exactly `unauthorized fulfiller`. This is the sentence the deployment on `onyx-1` recorded, and
  the page quotes it, so the pattern may not reword it.
- **D4.** A delegate's report moves the job to `reported` and records the observed value and the
  answer without deciding; `ReportState` reads the counter proposal that now gates it.
- **D5.** `RevokeDelegation(id)` belongs to the granter, returns the grant with its revocation
  height, and a second revoke refuses naming the first height. `GrantState(id)` reads `active`,
  `expired` or `revoked`.

## A. Approvals

- **A1.** `Delegate` refuses an empty countersign set, a threshold below one, a threshold above the
  number of named countersigners, the same address named twice, and an expiry at or below the
  current height. An unbounded permission is the failure the package exists to prevent.
- **A2.** `ApproveReport(id)` records consent only from a named countersigner; the proposer may not
  self-approve unless the set names them; the same address approving twice refuses.
- **A3.** The decision lands exactly when the threshold is met and not before: below it, `Status`
  still reads `reported`. When it lands, the realm applies the same deterministic rule
  (`observed <= limit`) it applies to a direct report, so delegation changes who reports and not
  what counts as an answer.
- **A4.** `WithdrawApproval(id)` takes one yes back before the threshold is met. After the decision
  the library refuses because the proposal executed, and the job's state does not change.

## S. Disputes

- **S1.** `Contest(id, adjudicator, reasonDigest, windowBlocks)` is open to the requester and the
  named fulfiller only, only after a decision, once per job, and only at or below
  `decided + windowBlocks`. It records a `disputes` value whose deadline is that height, with one
  adjudicator named by address and the digest of the reason it was opened.
- **S2.** Contesting moves the job to `contested` and keeps the decision readable as `stands=`. A
  contested acceptance stops counting as a standing one.
- **S3.** `Resolve(id, outcome)` is the adjudicator's alone, only inside the deadline, and accepts
  `upheld` or `dismissed` and nothing else. Dismissed restores the standing decision. Upheld sets
  `overturned`, and when the standing decision was `accepted` the accepted counter is decremented.
- **S4.** `CloseUndecided(id)` after the deadline sets `undecided`, which is neither `accepted` nor
  `rejected`: a timeout is recorded as nobody deciding. It also stops a contested acceptance from
  counting.
- **S5.** Every new entry point requires the transaction signer, so a code realm calling the
  pattern is still refused with `caller must be the transaction signer`.

## R. The simple path and the record

- **R1.** Without a delegation, a contest or a report, `Request`, `Fulfill`, `BindPayload`,
  `PayloadState`, `CheckPayload` and `Status` behave exactly as before, and the three existing
  tests pass with their assertions unchanged.
- **R2.** `Render` gains `report=`, `contest=`, `delegation=` and `stands=` keys and keeps every
  existing key, so a reader written against the current output still parses.
- **R3.** The template ships the three libraries it now uses (source, module file, `gnowork`
  entry), so a scaffold outside this repository builds with no network fetch.
- **R4.** The generated README and `realm patterns show` name what the starter still leaves to the
  application (who adjudicates, what a window is worth, who countersigns, what happens to value)
  and do not imply attested execution.

## How this will be graded

Each clause enters the rubric as one criterion in the `realm-job` group, read by one named
`gno test` run in the collected `unit` read: a clause's read is a `--- PASS: Test…` line, so the
refusal text it asserts is what carries the point. `TRACKED` and `TEMPLATES` counts rise with the
three shipped libraries, and the deploy gate's transaction count rises from three to six because
the staged bundle now carries the libraries the realm imports.
