---
name: authorized-relay
description: Let an off-chain worker fetch a source and submit evidence to a realm, with a bound on what it may fetch and an explicit statement of what the submission proves. Use when a realm acts on external data, when a reviewer asks how a source URL is constrained, or when someone describes the worker as trusted, verified or attested and the record only supports "authorized relay".
---

# authorized-relay

This is the shipped name for the skill drafted as `attested-http`. Phase 0's attestation spike found
no attestation this runtime can produce or this release can verify, so MILESTONES 1.6's fallback
applies and the worker is labelled an **authorized relay** in `README.md` and `TRUST.md`. The label
is the point: a signature authenticates *who submitted*, and an allowlist bounds *what was fetched*;
neither makes the source true, and nothing here proves that the code that fetched it is the code you
read.

## Pinned reference

- [`evidence_worker.py`](../../evidence_worker.py) — `valid_source`, `parse_sources`,
  `fetch_source`, `validate_source`.
- [`evidence_gateway/evidence.gno`](../../evidence_gateway/evidence.gno) — `validSource` and the
  `Request` guard that re-checks every source on chain.
- [`EVIDENCE_CRITERIA.md`](../../EVIDENCE_CRITERIA.md) — clause 2 (fetch, hash, validate structure
  and generation time, compute independently), clause 6 (the limits, stated).
- Battery cases `source-not-allowed-rejected`, `source-newline-rejected`,
  `snapshot-hash-matches-chain` in the `evidence-battery` gate.

## What the allowlist actually bounds

The worker side is two checks, and both are on the URL string before any request:

```python
len(source) <= 200 and source.startswith(SOURCE_PREFIX)
```

`SOURCE_PREFIX` is `https://earthquake.usgs.gov/earthquakes/feed/`. The fetch itself adds three
constraints: redirects are refused (`NoRedirect`), environment proxies are ignored
(`ProxyHandler({})`), and at most 1,000,001 bytes are read, so a response over 1,000,000 fails as
`source too large` rather than being buffered.

The realm side is **stricter**, and deliberately so. Its `validSource` refuses any byte outside
printable ASCII, because `Render` writes one `key=value` line per field and a newline or a space
inside a source would forge a second line such as `state=fulfilled`. That check is not in
`parse_sources`; it is the realm's. A worker that forwards such a source is refused on chain and
loses a transaction — it does not forge state.

## Working example

[`examples/allowlisted-feed.sh`](examples/allowlisted-feed.sh) validates an allowlisted feed with a
two-event fixture generated at run time: one event at or above the clause's 5.5 threshold, one
below it.

```sh
sh skills/authorized-relay/examples/allowlisted-feed.sh
```

Observed (exit 0):

```text
source  https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_day.geojson
allowed True
facts   events=2 qualifying=1 maximum=5.9 decision=review
```

`validate_source` is where "fresh" is given a meaning: the document must be a `FeatureCollection`
whose `metadata.url` is the source that was fetched, whose `count` equals the number of features,
and whose `generated` timestamp is no older than fifteen minutes and no more than a minute in the
future. Every event's time must fall inside the preceding day and its magnitude inside a plausible
range. The decision (`review` or `no_review`) is computed from the bytes, not taken from them.

## Failing example

[`examples/unlisted-source.sh`](examples/unlisted-source.sh) submits a host outside the prefix, and
an allowlisted path past the 200-character bound.

```sh
sh skills/authorized-relay/examples/unlisted-source.sh
```

Observed (exit 1):

```text
refused: source not allowed for a source outside the prefix
refused: source not allowed for a source longer than 200 characters
```

Both are refused before a request is opened. The example exits 2 if either is accepted, so a
weakened boundary cannot pass as a working example.

## What the submission proves

A result carries the source URL, the SHA-256 of the exact bytes, the source's generation time, and
the independently computed facts. The realm stores them and refuses a digest that does not match
the snapshot the worker submitted. The battery recomputes the hash outside the realm
(`snapshot-hash-matches-chain`) and compares it with both digests on chain.

That is integrity relative to a retained snapshot. It answers "did these bytes change?" and "did
the realm record these bytes?", and nothing else.

## What this does not prove

- **Source truth, completeness or authenticity.** The allowlist bounds a host and path; it does not
  verify a publisher. A compromised or lying feed inside the prefix passes every check here.
- **Who produced the evidence.** The worker is an unauthenticated test worker, and the label is
  authorized relay, not attested. A signature over the result identifies the submitter and stops
  there.
- **Freshness as a service.** The fifteen-minute window is a validation rule applied at submission;
  it is not monitoring, and a realm that reads state later is reading a stored observation.
- **That the model and the independent calculation agreed.** A mismatch is recorded as `disputed`,
  never silently resolved; agreement is evidence of agreement, not of correctness.
