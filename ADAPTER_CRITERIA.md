# Source adapter and scheduling criteria

Written before implementation. Local experiment on a disposable chain; no
provider call, no credential, no settlement. Follows `AUTH_CRITERIA.md` and
`COMPOSE_CRITERIA.md`; the user-only guards, the per-request fulfiller check
and the disputed-state rule are unchanged.

Scope: the last gap the owner queued. The worker fetches one hardcoded feed
and nothing schedules or deduplicates work, so the lab cannot yet adapt to a
different published source or survive a restart.

## S. Source adapters

- **S1.** A job names its sources. `Request(cur realm, key string, sources
  string, fulfiller string, deadlineBlocks int)` accepts only sources in a
  compile-time allowlist and
  panics `source not allowed` otherwise. Amended 2026-12-15: quoted as shipped,
  with one `sources` list of 1 to 3 feeds in place of the single `source`
  parameter; the allowlist requirement is unchanged. The matching clause is
  resolved from
  the allowlist rather than accepted as free text, so no caller can put
  arbitrary prompt text in a job.
- **S2.** Two real USGS feeds are allowlisted (past-day M4.5+ and past-day
  M2.5+), and a job records which one it used; `Render` returns the source and
  the resolved clause for that job. Amended 2026-12-16: the clause is one
  constant shared by both feeds rather than resolved per feed. Both feeds
  state a magnitude, the threshold is the same for each, and the worker reads
  the clause back from the job, so a per-feed clause would add no distinction
  the shipped reads can make.
- **S3.** The worker fetches the source named by the job, rejects a snapshot
  whose metadata URL is not that source, and builds the prompt from that
  job's clause. A snapshot for one feed cannot satisfy a job for another.
- **S4.** Fixture tests cover a job on each allowlisted feed and the rejection
  of an unlisted source.

## K. Scheduling and idempotency

- **K1.** `Request` takes an idempotency key. Reusing a key panics
  `window already requested`; the first job with that key is unchanged.
  An empty key is allowed and means no deduplication.
- **K2.** A `scheduler.py` policy module computes a window id from a configured
  interval and wall clock, and decides whether a window still needs a job.
- **K3.** On chain, two ticks create two jobs with distinct window keys, the
  worker fulfills each, and replaying the first window's key is rejected. This
  is what lets a restarted scheduler avoid a second job for the same window.
- **K4.** Missed windows are visible: a plan for a window that already has a
  job reports `skip` with the existing key, and the tick prints it.

## L. Limits

- **L1.** The scheduler is a policy module plus scripted ticks. There is no
  long-running daemon, no keeper integration, and no catch-up of missed
  windows beyond reporting them.
- **L2.** The allowlist is compiled in. Adding a source means redeploying the
  realm; there is no registry, no per-source schema validation beyond the USGS
  GeoJSON checks, and no source-authenticity signal.
- **L3.** No TEE, no durable public anchor, no settlement, no provider call.
