# Claimwright product release gates

Claimwright is a toolkit for building, testing, verifying, and deploying apps on Gno.land. The guest onboarding sequence is **inspect → scaffold → run**, not the limit of the product. The agreement is one example built with the toolkit. Keep the existing Python CLI and deployed package paths compatible.

## Toolkit coverage

- **SDK:** Expose the starter and library catalogue, reusable read-only Gno query primitives with explicit network and realm provenance, and local evidence helpers for JSON projection, capsule and envelope validation, and digest inspection. Keep agreement-specific parsing separate from the general client. Cross-check shared formats and digests against the existing Python CLI with the same fixtures, including refusals. Document which operations are portable SDK functions and which need the local runtime.
- **npm CLI:** Package the existing developer workflow, not a jobs-only command set. Prove a clean install can discover starters, scaffold a project, check prerequisites, run local build and chain tests, replay a recorded failure, inspect an evidence artefact, and plan a deploy without signing. Keep the existing CLI's explicit boundaries for provisioning and broadcast.
- **Agent skill:** Guide a developer through choosing a starter, scaffolding, testing, debugging a refusal, and inspecting evidence or staging a deploy. Examples use the shipped CLI rather than hand-written substitutes. A tool refusing a request is a test result, not a reason to bypass permissions.
- **UI:** Lead with starters, libraries, CLI quickstart, and verification tools. Give these surfaces their own navigation and runnable examples. The job explorer lives under Examples; it is not a prerequisite for browsing the toolkit. Label local-only workflows as local and offer the exact command instead of simulating execution.

## 1. Inspect: SDK and guest UI

- A TypeScript consumer can install the packed SDK and read agreement job 1 on Onyx without a wallet, checkout, or server secret. The read identifies the network, realm, job, and evidence source. Compare the returned state, standing decision, approval, and contest against the chain's own render. Display grant expiry as live state, not a historical receipt.
- Missing jobs, malformed output, and RPC failures are distinct. Show unavailable data as unavailable. The legacy render is not a structured ABI; untrusted text must not override the decision fields, and ambiguous output must fail closed.
- A cold visitor can reach the toolkit quickstart or inspect the live demo in at most two clicks. Show loading, missing, and retryable failure states where data is fetched. Preserve the historical proof report as a separate page.

## 2. Scaffold: npm CLI and agent skill

- From a fresh directory, install the packed CLI tarball, invoke its npm executable, scaffold an agreement project, and reproduce an acceptance and a refusal with the pinned toolchain. Document Python 3.10+ and supported platforms. No installation script downloads binaries or uses an ambient keybase; provisioning stays explicit.
- The CLI tarball contains the reviewed Python runtime, pins, and starter files, not checkout metadata, caches, credentials, or project state. The npm executable preserves the caller's directory, arguments, and command exit status. A clean install can list starters with an empty toolchain home and refuses to scaffold until provisioning is requested.
- The portable Claimwright agent skill follows the Agent Skills format and uses the same shipped commands. Verify one working example and one refusal. It never requests private keys or silently signs, broadcasts, or publishes.

## 3. Run: wallet-approved Onyx workflow

- Use a wallet-owned testnet account, never a hosted signing key. Preview the expected network, realm, function, arguments, and fee before opening wallet approval; refuse a chain mismatch, allow cancellation without rebroadcast, and distinguish broadcast from confirmation and the updated job state.
- Demonstrate one real testnet job with recorded transaction and readback, plus user rejection and wrong-network checks. Do not test with mainnet funds. npm publishing and chain writes require owner approval; a UI preview is not authorization.
