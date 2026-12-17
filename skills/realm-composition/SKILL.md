---
name: realm-composition
description: Call one realm's entry points from another realm, and keep caller identity straight at every edge, when work spans packages — a realm opening a job for itself, a consumer reading another realm's state, or a user-only entry point that a realm must not reach. Use when a cross-realm call is refused, when "who called me" and "who is the transaction signer" are being conflated, or when a realm-to-realm design needs its identity checks named.
---

# realm-composition

A cross-realm call is not a function call with a different address. Three things change at the
edge, and the compiler enforces the first:

1. A function that may be called across realms takes `cur realm` as its first parameter.
2. The crossing argument is `cur` or `cross(rlm)` — there is no `cross(path)` for the caller to
   forge.
3. Inside the callee, `cur.Previous()` names the **immediate caller**: the package for a code
   realm, the user realm for a user call. `cur.Address()` names the callee, not the caller.

That third fact is the one that produces bugs, because the address of a calling package is derived
from its path, and for an ephemeral `maketx run` realm the address is the signer's. Identity is
therefore `IsUserCall()` plus the package path, not an address comparison alone.

## Pinned reference

- [`phase0_crossing/crossing_test.gno`](../../phase0_crossing/crossing_test.gno) —
  `TestObserveCallers` prints the same callee called from a user realm and from a code realm, with
  `previous`, `previous_addr`, `previous_path`, `is_user_call`, `origin_caller`, `self`, `self_addr`.
- [`gateway/gateway.gno`](../../gateway/gateway.gno) — `Request(cur realm, worker string)` is
  user-only: it panics with `caller must be the transaction signer` unless
  `cur.Previous().IsUserCall()`.
- [`COMPOSE_CRITERIA.md`](../../COMPOSE_CRITERIA.md) — C1 (a code realm creates a job as itself; a
  code realm calling the user-only `Request` is still rejected), C4 (identity at every edge), D1
  (ephemeral realms carry the distinction in `requester_kind` and the package path).

## The two-package fixture

`gno test` compiles one package, so a cross-package call needs a workspace. At the pinned v1.9.0
the marker is **`gnowork.toml`** (read from `gnovm/pkg/packages/load.go`, `findLoaderContext`), and
an empty file is enough: packages under the workspace root are resolved by the module path in their
`gnomod.toml`. There is no `go.work` equivalent and no `replace` needed for local siblings.

Both examples build that workspace in a scratch directory and copy `gateway/gateway.gno` into it,
printing its sha256 first, so the call reaches the shipped bytes and the copy is visible rather
than assumed.

## Working example

[`examples/user-opens-a-job.sh`](examples/user-opens-a-job.sh) presents a user realm and calls the
shipped `Request`.

```sh
sh skills/realm-composition/examples/user-opens-a-job.sh
```

Observed (exit 0):

```text
id: 1
```

The job id is the return value the realm recorded. A user call is the only kind `Request` accepts,
and the test says so by presenting a user realm rather than hoping the harness does.

## Failing example

[`examples/realm-is-refused.sh`](examples/realm-is-refused.sh) calls the same entry point from a
package, in the shape a consuming realm would use: a `caller` realm whose `Open` function forwards
the call.

```sh
sh skills/realm-composition/examples/realm-is-refused.sh
```

Observed (exit 1):

```text
refused: caller must be the transaction signer
the previous realm was the caller package, not a user; the panic aborted the call
```

This is the case that makes "a realm can create a job" and "a realm can use the user path" two
different statements. Inside `Request`, `cur.Previous()` is the `caller` package, so
`IsUserCall()` is false and the guard fires. The panic aborts the whole call — no id is
incremented, no state is written — and a cross-realm panic cannot be recovered by the caller, which
is why the example's verdict is "the VM refused" and not "the caller caught it".

## Reading identity off an edge

| Read | Answers | Does not answer |
| --- | --- | --- |
| `cur.Previous().IsUserCall()` | user call or code call | which user, for a code realm |
| `cur.Previous().PkgPath()` | the calling package | that the package's code is what you reviewed |
| `cur.Previous().Address()` | the calling package's derived address | the transaction signer, for a `run` realm |
| `unsafe.OriginCaller()` | the transaction's signer | who called the callee; it is `tx.origin` and carries a phishing class |

Guard user-only entry points with `cur.Previous().IsUserCall()`. Do not compare
`cur.Previous().Address()` to a stored user address and call that "user-only": a `run` realm's
address is the signer's, so the comparison can be satisfied by an ephemeral realm. If a realm must
be recognized, record `requester_kind=realm` and the package path when the job is created (C1, D1),
and compare those.

## What this does not prove

- That the calling realm is trustworthy, or that the code at its path is the code you audited.
- That a caller's grant or approval is real. A cross-call carries the caller's authority; this
  skill shows how that authority is identified, not how it is granted or revoked.
- That a multi-transaction workflow is atomic. Two cross-calls in one transaction fail together;
  two transactions do not, and a later failure does not undo an earlier commit.
- Anything about attestation or custody. The worker in these examples is still an authorized relay.
