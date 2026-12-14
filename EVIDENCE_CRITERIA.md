# Source-backed realm experiment criteria

Written before implementation. This is a local, hypothetical workflow, not
product authorization, an actual agreement, an emergency alert or settlement.
The existing broad Realm Protocol roadmap remains intact.

1. A committed local realm request specifies a hypothetical clause: an
   analyst review is needed if the cited USGS worldwide past-day M4.5+ feed
   contains at least one event of magnitude 5.5 or greater.
2. A separate worker retrieves the published USGS GeoJSON, records the exact
   raw bytes and SHA-256 digest, validates the feed's structure and
   generation time, and independently computes the clause result. Invalid,
   missing or stale data must not be presented as fresh. Fixture tests cover
   both sides of the threshold, equality, no events, malformed data, and
   stale/future generation time.
3. The worker asks a named model to explain the clause using only the supplied
   facts and source reference. Validate its structured response and compare
   its decision with the independent calculation without silently changing
   a mismatch. Fixture tests cover errors, refusals, invalid responses and
   mismatches; none may trigger a false accepted match.
4. A later local-chain transaction records the cited source URL, hash,
   source-generation time, model response and independent decision. A chain
   query must return those fields, and an independent hash of the retained
   raw snapshot must match the on-chain hash. A duplicate must not modify
   accepted state.
5. Run fixture checks before any paid model call. Before the live call,
   present the actual public prompt, provider/model, output limit, pricing
   and requested spending approval. Use a single call, no retries, no
   fallback, and no secrets in prompts, logs, repository or chain.
6. Label the limits: the source snapshot and model output are submitted by
   an unauthenticated test worker. A hash proves byte integrity relative to
   the retained snapshot, not source authenticity, completeness or truth;
   the chain does not verify the model, and real-time freshness is not
   guaranteed. No money moves and no TEE or production security is claimed.
