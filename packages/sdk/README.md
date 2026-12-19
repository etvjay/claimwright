# Claimwright SDK

Read Gno realms and package files without a wallet or API key. Job support is
optional: attach an adapter to the realm reader, or use the agreement demo adapter.

| Entry point | Purpose |
| --- | --- |
| `@claimwright/sdk` | Starter and library discovery, network configuration, and compatibility exports |
| `@claimwright/sdk/realms` | Render any Gno realm or read a package file |
| `@claimwright/sdk/jobs` | Read a job using your realm's response format |
| `@claimwright/sdk/evidence` | Hash and compare exact artefact bytes |
| `@claimwright/sdk/patterns/agreement` | Read the deployed agreement demo on Onyx |

```ts
import { onyxNetwork } from "@claimwright/sdk";
import { createGnoReader } from "@claimwright/sdk/realms";
import { onyx, readAgreementJob } from "@claimwright/sdk/patterns/agreement";

const reader = createGnoReader(onyxNetwork);
const moduleFile = await reader.readFile(onyx.agreement, "gnomod.toml");
console.log(moduleFile.source, moduleFile.text);

const job = await readAgreementJob(1);
console.log(job?.state, job?.report, job?.contest);
```

`null` means the realm returned “not found.” `AgreementReadError` separates RPC
failures from malformed responses. The SDK reads the agreement's legacy text
render, not a stable ABI. It deliberately refuses multiline on-chain text rather
than allowing text fields to be confused with decision fields. It does not sign,
send transactions, or verify claims made by the worker.

The generic reader labels results with the configured network and actual query
URL. This is provenance, not independent proof that a custom RPC endpoint is
honest or serves the configured chain.

`listStarters()`, `getStarter(key)`, and `listLibraries()` use a catalogue
generated from the scaffold sources. Library module paths describe the bundled
source, not an address where the library was deployed.

`digestBytes(bytes)` matches `realm verify` for the raw capsule manifest digest.
`verifyDigest(bytes, expected)` checks byte integrity, not authenticity. Neither
function canonicalizes an envelope, extracts a policy, or validates a manifest.
Use the Python CLI for those operations until the SDK implements their formats.

Requires Node 22+ or a modern browser with Fetch, AbortSignal, and Web Crypto
(a secure context for evidence hashing). From this checkout, run `npm ci` and
`npm test` in this directory; the parity checks also require Python 3.10+.
After changing starter metadata, run `npm run generate:catalogue`.
