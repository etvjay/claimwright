# Authorization and lifecycle criteria

Written before implementation. This is a local, hypothetical workflow, not
product authorization, an actual agreement or settlement. It follows
`EVIDENCE_CRITERIA.md` and does not weaken any of its requirements. The broad
Realm Protocol roadmap remains intact.

Scope: close the gap named in the evidence report — any caller could submit a
fulfillment. That gap is what keeps the experiment at "demo" rather than
something another person could rely on.

## Design constraint found before writing code

In the pinned release, `Init(cur realm)` is defined by several examples but no
Go code invokes it at `addpkg`, so a realm cannot capture a deployer as admin.
Caller identity must come from `cur.Previous()` inside a crossing function
(`func F( cur realm, ...)`), per the vendored `gno-interrealm.md`; reading
`chain/runtime/unsafe` in a crossing function is prohibited.

Therefore authorization is per request: the requester names the address that
may fulfill it. This removes any admin bootstrap race and matches milestone
1.1's "authorized fulfillers".

## A. Authorization (state reads on the pinned local chain)

- **A1.** `Request(cur realm, key string, sources string, fulfiller string,
  deadlineBlocks int)` records
  requester address (`cur.Previous().Address()`), the named fulfiller address,
  and an absolute deadline height. `Render` exposes `requester`, `fulfiller`,
  `deadline_height`. Amended 2026-12-15: the declaration is quoted as shipped.
  The `key` and `sources` parameters were added by `ADAPTER_CRITERIA` S1/K1 and
  `CITATION_CRITERIA` N1, each committed before the code that shipped it; the
  authorization requirement above is unchanged.
- **A2.** Only the named fulfiller may call `Fulfill`. A fulfillment signed by
  the requester or by any other key panics and leaves state unchanged.
- **A3.** `Request`, `Cancel` and `Fulfill` require a direct user call
  (`cur.Previous().IsUserCall()`); a call relayed by another realm is rejected.
- **A4.** The requester may `Cancel` a pending request. A non-requester cannot.
- **A5.** A request past `deadline_height` cannot be fulfilled; the rejection
  leaves state unchanged.
- **A6.** Any user call may `Expire` a request past its deadline; an expired
  request cannot be fulfilled afterwards.
- **A7.** A duplicate fulfillment panics and leaves state unchanged.
- **A8.** A fulfillment naming an unknown request ID panics and leaves the
  existing request unchanged.
- **A9.** Several requests coexist; each keeps independent state, and
  `Render("<id>")` returns that request or `not found`.

## B. Preserved evidence semantics

- **B1.** All checks in `EVIDENCE_CRITERIA.md` still hold: retained raw
  snapshot, source and prompt digests, freshness window, independent
  threshold calculation, structured answer validation, `mode` label, and
  `fulfilled` versus `disputed`.
- **B2.** A disagreement is recorded as `disputed` and does not increment the
  cumulative `accepted` count; both decisions and the model answer are stored.
- **B3.** No case in this battery reads a credential or contacts a provider.

## C. Failure battery

- **C1.** One command runs every case above on a disposable local chain and
  exits nonzero if any case does not produce its expected read.
- **C2.** Each case prints a `CASE <name> PASS` or `CASE <name> FAIL` line and
  the observed rejection reason; the run ends with `CASES <passed>/<total>`.
- **C3.** Chain identity is printed at the start and verified unchanged at the
  end.
- **C4.** The fulfiller is a freshly generated disposable account in the
  throwaway keybase, funded from the upstream public development account so it
  can pay gas. No real wallet or key is used.

## D. Honest limits

- **D1.** Per-request authorization is a named-address check on a disposable
  chain, not a permission system: no key rotation, no multi-fulfiller set, no
  delegation, no revocation after acceptance.
- **D2.** A signature authenticates the submitter, not the truth of the source
  or the model. Nothing here proves source authorship, uses a TEE, anchors
  durably on a public chain, or moves money.
- **D3.** The realm stays undeployed and unauthenticated in every sense beyond
  A2. Deployment, naming and production hardening are open decisions.
