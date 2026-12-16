# Job Envelope and Execution Pod criteria

Written 2026-12-17, before the code.

Scope: PRODUCT.md makes Agent Capsule, Job Envelope and Execution Pod three different primitives
and says the Capsule tells you what *can* run, the Envelope what *this run* was asked and authorized
to do, and the Pod *where and under which controls* it ran. Only the Capsule has tooling
(`realm capsule validate`). This adds the other two:

- `realm envelope new|validate` — the invocation artifact, canonical, digest-addressed, and checked
  against the capsule that would run it.
- `realm pod run` — one invocation, one isolated local process, with the policy the capsule and the
  envelope jointly allow, structured logs, and a result bound to the envelope.

The rule that shapes both: a signature or a manifest authenticates a claim about authority, not
the truth of a response, and a pod may only claim the isolation it actually enforces.

## E. Envelope

- **E1.** `realm envelope new` writes a versioned, canonical JSON envelope from explicit inputs:
  chain, realm, job id, capsule digest, input digest, requester, permitted action, grant reference,
  deadline, attempt identity, and budget limits. The same inputs produce byte-identical bytes, so
  the envelope's digest is a stable name for the invocation.
- **E2.** `realm envelope validate <file> [--capsule <manifest>]` recomputes every digest it can
  and refuses: an unknown protocol version, a missing or empty field, a deadline that is not an
  RFC 3339 timestamp, a digest that is not `sha256:<hex>`, an envelope whose capsule digest does
  not match the manifest given, and an action the capsule does not permit. Each refusal names the
  field. Exit 0 valid, 2 refused.
- **E3.** The envelope carries no bearer authority and no secret. Validation refuses a plaintext key,
  a private key field, or a secret value; the envelope names a grant reference, never a grant.
  `realm envelope new` refuses to write one that contains either.
- **E4.** A result binds back to the invocation: `realm envelope bind <envelope> <result> --producer
  <id>` writes a binding naming the envelope digest, the result digest, the producer, and the
  evidence digest, and `realm envelope validate <envelope> --binding <file>` refuses a binding whose
  envelope or result digest does not match the bytes on disk. A binding is a claim about which
  invocation produced which bytes; it is not a claim that the bytes are correct, and `validate` says
  so in one line rather than implying otherwise.

## P. Pod

- **P1.** `realm pod run --envelope <file> --capsule <manifest> [--out <dir>]` runs the capsule's
  declared entry point once, in a fresh working directory, with the envelope on stdin. It refuses
  before starting anything when the capsule digest does not match the envelope, the action is not
  permitted by the capsule, the deadline has passed, or the attempt count is not positive. A
  refusal exits 2, names the reason, starts no process.
- **P2.** The child environment is scrubbed to a declared allowlist plus the pod's own variables.
  Secrets the capsule declares are supplied as references (`REALM_SECRET_REF_<NAME>` naming where
  the secret lives), never as values: the pod has no secret store and says so.
- **P3.** Resource limits are enforced, not advertised. Exceeding the envelope's wall-clock limit
  ends the run as `blocked` with the reason recorded; output beyond the envelope's byte limit is
  truncated and the record says it was truncated. A blocked run is not the application failing.
- **P4.** Every run leaves `pod.log` (JSON lines: start, the environment keys supplied, refusals,
  resource outcome, exit) and `pod-result.json` (envelope digest, capsule digest, producer, exit
  code, verdict, evidence digest, duration, peak RSS). The result verdict is derived from the
  worker's exit and the pod's own limits, never from what the worker says about itself.
- **P5.** Local-process mode enforces exactly three things: the preflight checks in P1, the
  environment scrubbing in P2, and the limits in P3. It does not sandbox the filesystem or the
  network, it does not attest anything, and it is only appropriate for code the operator already
  trusts. Both `pod.log` and `pod-result.json` record `"mode": "local-process"` and an
  `"isolation"` list naming what was and was not enforced, so no reader can mistake this for a
  container or a TEE.

## G. Gate

- **G1.** `realm envelope new` twice with the same inputs writes identical bytes; `validate`
  accepts the result; each of the refusals in E2 and E3 exits 2 naming its field.
- **G2.** A digest-mismatched capsule, an unpermitted action, an expired deadline and a zero
  attempt each exit 2 with no process started, and the run directory stays empty.
- **G3.** A worker that exits 0 within limits produces `pass` with a result naming the envelope
  digest; a worker that exceeds the wall-clock limit produces `blocked`; a worker that exceeds the
  output cap produces `pass` with truncation recorded; a worker that exits non-zero produces `fail`.
  The gate prints `ENVELOPE 4/4` and `POD 4/4`.
