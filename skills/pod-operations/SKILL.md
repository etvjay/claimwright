---
name: pod-operations
description: Run the local "pod" — one node process, one keybase, disposable chain state — and read what it exposes. Use when a worker needs a chain to settle against on a laptop or in CI, when you need to know which port and package path a local run uses, or when a second process already holds the port.
---

# pod-operations

A pod here is a **local process**, not a container and not a cluster: one
`gnodev` node serving one package from one project directory, with its own
keybase, its own chain id, and state that is thrown away when the process stops.
There is no daemon, no supervisor and no persistence. `realm dev` starts it,
`realm dev --check` starts it, reports what it exposed, and stops it again.

`realm` below means [`bin/realm`](../../bin/realm) in this repository: put
`bin/` on `PATH` (`export PATH="$PWD/bin:$PATH"` from the repository root),
or call it by path.

## Pinned reference

- `gnodev` and `gnoweb` from the pinned release `v1.8.1`, installed and verified
  by digest by [`realm/toolchain.py`](../../realm/toolchain.py). The local-node
  behaviour referenced is that release's own documentation:
  `docs/resources/gnodev.md` in the pinned source at
  `296f29ac3a70e2110bdc84c0975aa43625b31132` (installed under
  `~/.realm/toolchain/gno-v1.8.1/gno-src`).
- Fixed local endpoints, from [`realm/chain.py`](../../realm/chain.py): chain id
  `realm-local`, RPC `127.0.0.1:36658`, gnoweb `127.0.0.1:8888`. A different
  chain id than the one the node reports is an error, not a fallback.
- The keybase is the project's own `.realm/keybase` (mode `0700`); the node is
  never pointed at an ambient account.

## Working example

[`examples/start.sh`](examples/start.sh), run inside a scaffolded project
(`realm init <dir>`), with `realm` on `PATH` or `REALM=/path/to/bin/realm`:

```sh
sh examples/start.sh
```

Observed (exit 0), on a project scaffolded at `/tmp/demo` — the `keybase`,
`package` and `gnoweb` fields are the only ones that follow your project:

```json
{
  "ok": true,
  "chain_id": "realm-local",
  "rpc": "http://127.0.0.1:36658",
  "gnoweb": "http://127.0.0.1:8888/r/demo/demo",
  "keybase": "/tmp/demo/.realm/keybase",
  "package": "gno.land/r/demo/demo"
}
```

`--check` starts the node, waits until the RPC reports the expected chain id,
prints that object and stops the node. The node's own log is suppressed here and
streamed when you run `realm dev` without `--check`.

## Failing example

[`examples/busy-port.sh`](examples/busy-port.sh) holds `127.0.0.1:36658` for
forty seconds and then runs the same check. The node cannot bind, so the command
reports the node it does not have instead of pretending to have one.

```sh
sh examples/busy-port.sh
```

Observed (exit 1):

```text
holding 127.0.0.1:36658
the local node exited before it was ready:
Loader      ┃ I workspace detected root=/tmp/demo
Accounts    ┃ I default address imported name=faucet addr=g1jg8mtutu9khhfwc4nxmuhcpftf0pajdhfvsqf5
unable to setup proxy: failed to listen on tcp://127.0.0.1:36658
```

The workspace root in that output is the project directory the check ran in.

## What this does not prove

That the pod is available, replicated or durable. Every start is a fresh chain:
the state is gone when the process stops, and two pods on one machine are two
unrelated ledgers with the same chain id. Nothing here is deployed, and a local
pod is not a TEE or an audit boundary. The dev account and the faucet are
published test keys, which is exactly why this node refuses `-unsafe-api` in the
toolkit's invocation.
