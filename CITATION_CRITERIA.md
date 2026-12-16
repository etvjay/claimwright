# Citation and multi-source criteria

Written before implementation. Local experiment on a disposable chain; no
provider call, no credential, no settlement. Follows `ADAPTER_CRITERIA.md` and
does not weaken it.

Scope: the owner asked whether the sources an answer relies on can be pinned so
credibility can be checked, and whether the requester can name which sites are
polled. This adds both, and keeps the model unable to cause a fetch.

## N. Sources per job

- **N1.** `Request` accepts a comma-separated list of 1 to 3 sources. Each must
  be `https` on the allowlisted host and under its feed path; duplicates,
  empty entries, more than three, or any other host panic `source not allowed`.
  Amended 2026-12-16: the shipped panics are `source count must be between 1
  and 3` for a count outside the range and `duplicate source` for a repeat;
  every other refusal, including an empty entry, panics `source not allowed`.
  `gno test` asserts each of the three messages.
- **N2.** The job stores every source and, at fulfillment, one digest per
  source; the count in the fulfillment must equal the count in the request.
- **N3.** `Render` lists `source_count`, then `source_<n>` and
  `source_sha256_<n>` for each, so a reader can match each hash to its URL.
- **N4.** The clause is fixed by the realm and never supplied by a caller.

## Q. Quote-anchored citations

- **Q1.** The model answer is `{"decision","reason","citations":[{"id","quote"}]}`
  with at least one citation, at most one per source, ids drawn from the
  evidence set (`S1..Sn`), and quotes of 5 to 200 characters.
- **Q2.** The worker verifies each quote against the pinned bytes of the cited
  source after removing all whitespace from both. An unknown id, a quote that
  is absent, a duplicated id, or an empty citation list makes the answer
  invalid: no submission, no state change.
- **Q3.** Fixtures cover a present quote (accepted), an absent quote, an
  unknown id, and a decision with no citation (all rejected).
- **Q4.** The realm records the verified citation count with the answer, and
  the retained snapshots let a reviewer re-check each quote against the hash
  recorded on chain.

## M. No model-chosen fetches

- **M1.** No part of the model's output selects a URL. The worker fetches only
  the sources named in the request, and the realm rejects anything outside the
  allowlist before a job exists.
- **M2.** If a browsing tier is added later, it must be a separate provenance
  label, never merged with requester-designated sources. It is out of scope
  here.

## T. Honest limits

- **T1.** Quote presence proves the pinned bytes contained that text. It does
  not prove the source is truthful, authoritative, current, or complete, and
  it does not prove the model's reasoning is sound.
- **T2.** Whitespace-insensitive matching is weak: it cannot detect a quote
  assembled across unrelated fields.
- **T3.** The citation count is recorded as claimed and verified by the worker,
  which is unauthenticated. The realm itself does not parse the answer.
- **T4.** The allowlist is a compiled-in host and path prefix. It is policy, not
  publisher verification; TLS is whatever the client does by default.
- **T5.** No TEE, no durable public anchor, no settlement, no provider call.
