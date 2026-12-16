---
name: json-projection
description: Take one value out of a JSON payload a worker or a source returned, deterministically and within bounds, when a third party must be able to recompute the same answer from the same bytes. Use when a realm consumes external evidence, when a reviewer asks what exactly was read out of a document, or when null, missing and invalid are being treated as the same thing.
---

# json-projection

A realm cannot parse arbitrary JSON and should not try. What it can do is record a
digest and a projection: "these bytes, this path, this value" — where the projection
is a pure function of the bytes, so anyone holding them gets the same answer.

The selector is deliberately small: `$` root, `.member`, `[index]`. No wildcards, no
slices, no filters, no functions. A generous selector is one nobody else can
reimplement, and reimplementability is the entire point — it is what lets a reviewer
check a realm's evidence without trusting the worker that submitted it.

`realm` below means [`bin/realm`](../../bin/realm): put `bin/` on `PATH`
(`export PATH="$PWD/bin:$PATH"` from the repository root).

## Pinned reference

- [`realm/projection.py`](../../realm/projection.py) — `parse_path`, `select`, `projection`.
  The bounds are constants: `MAX_BYTES` 64 KiB, `MAX_DEPTH` 32, `MAX_SEGMENTS` 16.
- [`PROJECTION_CRITERIA.md`](../../PROJECTION_CRITERIA.md) — P1–P5 (the selector), L1–L3
  (the bounds and the honesty clause), G1–G2 (the gate).
- [`test_toolkit.py`](../../test_toolkit.py) `ProjectionTests` — the three-way distinction,
  the closed path language, and the bounds as tests.

## Working example

[`examples/found.sh`](examples/found.sh) projects `$.observations[1].value` out of a small
payload and prints the digest of both the input and the selected value.

```sh
sh skills/json-projection/examples/found.sh
```

Observed (exit 0):

```text
outcome  found
input    sha256:6d61b4ac83e524f35fe42405352798f186f1d5a017c26a0c352a3066b6d7fd9b
value    7
digest   sha256:10159baf262b43a92d95db59dae1f72c645127301661e0a3ce4e38b295a97c58
```

`digest` is the sha256 of the value's canonical bytes (`7` plus a newline), not of the
document: a worker can submit that digest with its result, and a reviewer recomputes it
from the same file.

## Failing example

[`examples/null-is-not-missing.sh`](examples/null-is-not-missing.sh) projects a member whose
value is `null`, then one that is genuinely absent. They are different answers, and a realm
that reads them as the same will accept a report nobody made.

```sh
sh skills/json-projection/examples/null-is-not-missing.sh
```

Observed (exit 1):

```text
outcome  null
input    sha256:6d61b4ac83e524f35fe42405352798f186f1d5a017c26a0c352a3066b6d7fd9b
--- and a member that is genuinely absent:
outcome  missing
input    sha256:6d61b4ac83e524f35fe42405352798f186f1d5a017c26a0c352a3066b6d7fd9b
```

The exit codes carry the same distinction: `found` is 0, `missing` and `null` are 1,
`invalid_path`, `invalid_json`, `oversized` and `too_deep` are 2. Nothing is ever
guessed, defaulted or raised.

## Using it inside a realm

The realm does not run this code. It receives the value and the digests, stores them with
the observation, and its evidence record carries `input_digest` and `value_digest`. A
reviewer with the original bytes runs the same path and compares two digests: if they are
equal, the realm recorded what the bytes say. If they are not, the worker submitted
something else.

| You have | You get |
| --- | --- |
| the bytes and the path | the value, the input digest, the value digest |
| the value digest only | a claim you cannot check |
| the input digest only | the knowledge that the bytes have not changed |

## What this does not prove

That the bytes are true, complete, recent or from the source they claim. A reproducible
projection proves what *these* bytes say. Authenticity is a different question with a
different answer — a signature over the payload, a source allowlist, or a trusted
publisher — and none of them is this command. An input that says `{"temperature": 7}` when
the thermometer read −4 projects perfectly.
