# Live realm-to-model feasibility criteria

Written before implementing the live realm-to-model experiment. Disposable
local chain only; no production gateway or public deployment.

1. Query the chain identity. Submit a request transaction containing a public
   prompt, then read that exact pending prompt from the realm.
2. A separate worker must take the prompt and request ID from the realm read,
   send one request to OpenRouter, and submit the actual returned text in a
   later local-chain transaction. Read the realm afterward and verify that its
   decoded text equals the provider response, with exactly one acceptance.
3. Before any paid call, test with key-free fixtures that the worker sends the
   queried prompt, accepts a genuine success path, and does not submit a
   fulfillment for a provider error, refusal, timeout, or invalid response.
   A duplicate fulfillment must leave accepted state unchanged.
4. Record provider, model, actual usage and elapsed time when available.
   Do not print or copy the existing provider key. One live request only,
   no retries, no fallbacks, at most 64 output tokens, and the selected
   provider price filters. The owner chose a $1 test budget and confirmed
   this workspace uses OpenRouter credits rather than BYOK. The existing key
   has a $50 server-side cap, not a $1 cap.
5. A local result is not proof of provider authorship, truth, freshness,
   external source provenance, authorization, TEE execution, production
   security, or synchronous on-chain HTTP. Label each limitation.
