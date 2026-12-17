---
name: agent-capsules
description: Write and check an Agent Capsule manifest — a versioned description of what an agent is allowed to ask for, with a pinned runtime. Use when an agent, worker, or keeper needs to ship its purpose, entry point, capabilities, schemas and fixtures as one reviewable file, before anything runs.
---

# agent-capsules

A capsule is a manifest, not a grant. `realm capsule validate` answers one
question: is this manifest well-formed and does it ask for anything it may never
have? It does not install, authorize or run anything.

`realm` below means [`bin/realm`](../../bin/realm) in this repository: put
`bin/` on `PATH` (`export PATH="$PWD/bin:$PATH"` from the repository root),
or call it by path.

## Pinned reference

- Manifest schema 1, enforced by [`realm/capsule.py`](../../realm/capsule.py) in
  this repository (`realm` 0.1.0).
- The runtime pin the manifest names must be a release tag and a full commit
  hash: `v1.9.0` and `fc88fda087bf7cc548bf725bde006feff7643ce9` are the pins the
  toolkit itself installs and verifies by digest (see `realm/toolchain.py`).
- The definition this implements is the Agent Capsule row in
  [`PRODUCT.md`](../../../PRODUCT.md) §3: "installing a capsule does not
  authorize it".
- Criteria: `TOOLKIT_CRITERIA.md` A5 and E1–E3.

## Required shape

`capsule` (schema number), `purpose`, `entry`, `runtime` (`release` and
`source_commit`), `capabilities`, `schemas`, `fixtures` (`accept` and `reject`),
`evaluation`. A capsule that omits either fixture is refused, because a capsule
with only a happy path has not described what it refuses.

## Working example

[`examples/capsule.json`](examples/capsule.json) — the starter capsule: it asks
for `chain` and `filesystem`, declines `model`, `network` and `secrets`, holds no
transaction authority, and names a pinned runtime.

```sh
realm capsule validate skills/agent-capsules/examples/capsule.json
```

Observed (exit 0):

```json
{
  "ok": true,
  "manifest": "skills/agent-capsules/examples/capsule.json",
  "capabilities": {
    "asked_for": [
      "chain",
      "filesystem"
    ],
    "declined": [
      "model",
      "network",
      "secrets"
    ]
  },
  "fixtures": {
    "accept": "fixtures/accept.json",
    "reject": "fixtures/reject.json"
  },
  "note": "a valid manifest is not an authorization: nothing was installed or run"
}
```

## Failing example

[`examples/moving-runtime.json`](examples/moving-runtime.json) is the same
capsule with `runtime` set to `{"release": "main", "source_commit": "main"}`: a
runtime that moves, so nothing about a run can be reproduced.

```sh
realm capsule validate skills/agent-capsules/examples/moving-runtime.json
```

Observed (exit 1):

```json
{
  "ok": false,
  "manifest": "skills/agent-capsules/examples/moving-runtime.json",
  "problems": [
    "runtime.release is not a release tag: 'main'",
    "runtime.source_commit is not a full commit hash: 'main'"
  ]
}
```

## What this does not prove

That the capsule's declared capabilities match what its code does. Validation
reads the manifest, not the worker: a manifest that declines `network` is only
honest if the program it names makes no network call. The capability list is a
review surface, and a person still has to read the code behind it.

Nothing is deployed, audited, or run in a TEE. No manifest here moves value.

### A model is a policy, not a capability

`capabilities.model` is not a boolean. A capsule that asks for a model names five things:
`provider_class` (one of `openrouter`, `local`, `fixture`), `model` as `provider/model`,
`max_tokens` between 1 and 20000, a positive `max_price_per_million`, and `on_refusal`
(`record` or `stop`). `"model": false` still means no model. `"model": true` is refused by name,
because an unbounded model call is the one limit a capsule cannot honestly claim to hold.

Validate-time refusal is the whole point: the violation is caught before anything runs, not at the
first expensive request. The policy's digest travels with the result, so a reader can tell which
ceilings produced it without holding the manifest.
