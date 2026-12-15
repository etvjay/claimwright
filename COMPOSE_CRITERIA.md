# Realm-to-job composition criteria

Written before implementation. Local experiment on a disposable chain; no
provider call, no credential, no settlement. Follows `AUTH_CRITERIA.md` and
does not weaken it: the user-only guards on `Request`, `Cancel`, `Fulfill` and
`Expire` stay exactly as they are, and the existing unit and chain batteries
must keep passing unchanged.

Scope: the owner named "realm to job to realm" as a missing piece. A realm
currently cannot create a job at all, because every entry point requires a
direct user call. This adds the composition edge without opening the user
paths.

## C. Composition

- **C1.** A code realm may create a job as itself through
  `RequestFromRealm(cur realm, key string, sources string, fulfiller string,
  deadlineBlocks int)`. The job records the
  calling realm's address and `requester_kind=realm`. A user call to
  `RequestFromRealm` is rejected, and a code realm calling `Request` is still
  rejected. Amended 2026-12-15: the declaration is quoted as shipped; the `key`
  and `sources` parameters were added by `ADAPTER_CRITERIA` S1/K1 and
  `CITATION_CRITERIA` N1 before this entry point shipped, and the composition
  requirement is unchanged.
- **C2.** `Status(cur, id)` is a crossing read that returns the job's state,
  independent decision, model decision and source digest to any caller without
  writing state or accepting a fulfillment.
- **C3.** On chain, a `maketx run` realm creates a job and asserts in the same
  transaction that `Status` reports `pending`; the named worker key then
  fulfills it; a second run realm reads `state=fulfilled` with the expected
  source digest.
- **C4.** Identity stays distinct at every edge: the recorded requester is the
  realm address, not the signing account; the fulfiller is the named address
  and not the requester; the reading realm only observes.
- **C5.** Existing gates keep their reads: `gno test`, `gno lint` and the
  16-case evidence battery pass after the change.

## D. Limits

- **D1.** `maketx run` realms are ephemeral. Nothing here registers a consumer
  realm, grants it standing, or lets it be addressed later; a real consumer
  realm would be a deployed package, not a run script. Observed while testing:
  a run realm's `cur.Previous()` reports the run path as its package path but
  the **signer's** address, because the VM extracts the address from the run
  path. For ephemeral realms the realm/user distinction therefore lives in
  `requester_kind` and the package path, not in the address.
- **D2.** Any realm may create a job naming itself. That is harmless here
  (jobs cost only gas and only the recorded requester can cancel), but it is
  not a permission system.
- **D3.** No TEE, no source attestation, no durable public anchor, no
  settlement, and no provider call are added or claimed.
