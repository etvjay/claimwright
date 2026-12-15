---
name: agent-permissions
description: Decide what an agent may never hold, and check it. Use when a manifest, config or startup flag would give an agent authority over value, custody of assets, an unpinned runtime, or a plaintext secret — and you need the refusal to be a command, not a convention.
---

# agent-permissions

Permission in this protocol is a refusal first. An agent reports, fetches and
proposes; the realm's deterministic rule settles, and a named person approves.
Three things a capsule may never hold by default: transaction authority, custody
of assets, and an unpinned runtime. Secrets never travel in a manifest.

`realm` below means [`bin/realm`](../../bin/realm) in this repository: put
`bin/` on `PATH` (`export PATH="$PWD/bin:$PATH"` from the repository root),
or call it by path.

## Pinned reference

- The forbidden list and the plaintext-secret rule are enforced in
  [`realm/capsule.py`](../../realm/capsule.py) (`FORBIDDEN`, `SECRET_KEYS`).
- The starter capsule's own manifest carries `"transaction_authority": false`
  explicitly, so a reviewer can see the value rather than infer it from absence.
- Criteria: `TOOLKIT_CRITERIA.md` A5 and E3; the "no permissions granted by
  default" rule in [`PRODUCT.md`](../../../PRODUCT.md) §3.

## Working example (the refusal)

[`examples/transaction-authority.json`](examples/transaction-authority.json) is
the starter capsule plus `"transaction_authority": true`.

```sh
realm capsule validate skills/agent-permissions/examples/transaction-authority.json
```

Observed (exit 1):

```json
{
  "ok": false,
  "manifest": "skills/agent-permissions/examples/transaction-authority.json",
  "problems": [
    "a capsule may not hold transaction authority (capabilities.chain.transaction_authority=True)"
  ]
}
```

## The same manifest with that field removed

[`examples/transaction-authority-removed.json`](examples/transaction-authority-removed.json)
is byte-identical except that the field is gone. The only change is the grant.

```sh
realm capsule validate skills/agent-permissions/examples/transaction-authority-removed.json
```

Observed (exit 0):

```json
{
  "ok": true,
  "manifest": "skills/agent-permissions/examples/transaction-authority-removed.json",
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

## Two more refusals, for the same reason

```sh
python3 - <<'PY'
import json, pathlib
manifest = json.loads(pathlib.Path("skills/agent-permissions/examples/transaction-authority-removed.json").read_text())
manifest["capabilities"]["custody"] = True
manifest["runtime"]["allow_unpinned"] = True
manifest["env"] = {"SIGNING_SEED": "placeholder-not-a-secret"}
pathlib.Path("/tmp/three-problems.json").write_text(json.dumps(manifest))
PY
realm capsule validate /tmp/three-problems.json
```

Observed (exit 1):

```json
{
  "ok": false,
  "manifest": "/tmp/three-problems.json",
  "problems": [
    "a capsule may not hold custody of assets (capabilities.custody=True)",
    "a capsule may not run an unpinned runtime (runtime.allow_unpinned=True)",
    "env.SIGNING_SEED carries a secret in plaintext; pass it at run time instead"
  ]
}
```

## What this does not prove

That a program without these fields is safe. Validation refuses what the
manifest declares; a program that reads a key from the environment, or opens a
socket, does so whether or not the manifest mentions it. The refusal here
protects against a manifest that *asks* for authority, which is the case a
reviewer would otherwise have to notice by reading JSON.

Nothing is deployed, audited, or run in a TEE. No manifest here moves value.
