# Quickstart

One path, on a clean machine, with the exact output of each command. Every block
below was copied from a run on 2026-12-15 (Linux, Python 3.14.8). Nothing is
deployed, no paid call is made, and no wallet is touched: the accounts are fresh
test keys inside the project directory.

## What you need

- Linux amd64 or macOS with Python 3.10 or newer (`python3 --version`).
- `git` on `PATH`.
- Network access for the first provision, and about 400 MB of disk.
- Ports `36658` (RPC) and `8888` (gnoweb) free.

## 1. Clone and check what is missing

```sh
git clone <this repository> realm-ai-lab
cd realm-ai-lab
export PATH="$PWD/bin:$PATH"       # so `realm` means this checkout
realm --version
realm doctor
```

The blocks below were captured by running the checkout's own `bin/realm`; on
`PATH` it is the same command under the name `realm`.

`doctor` reports before it downloads anything. On a machine without the toolchain
it exits **3**:

```text
realm 0.1.0 doctor

ok   python          3.14.8
FAIL toolchain       not provisioned at /root/.realm/toolchain/gno-v1.9.0
     run: realm doctor --provision
FAIL project         no realm project here: run `realm init <dir>` or move inside one
     run: realm init <dir>
ok   port free       127.0.0.1:36658
ok   chain identity  realm-local (disposable local node)

this command broadcasts nothing and prints no key material
```

## 2. Provision the pinned toolchain

```sh
realm doctor --provision
```

Each binary and the source checkout is downloaded and its digest compared with
the pin before use. Observed (exit **1**, because there is still no project):

```text
ok   gno_linux_amd64 8fd0cb38dee165891aceeb225c65d97d5ffdb4424109854472f07e45e4175d92
ok   gnokey_linux_amd64 196938766ca6123404c415a40537cce455af0715c8b54f15445866ea95e035f6
ok   gnodev_linux_amd64 22f8c60290440c143e4c0e041f2ff733fa35db1cce85f7ea510a42d7a9db1d3f
ok   gnoland_linux_amd64 38ca41d2b5f971d7a98fe834a9f4437ed3203c718e687868364c74e22a2a8d37
ok   gno-src         fc88fda087bf7cc548bf725bde006feff7643ce9
ok   gno version     gno version: v1.9.0
```

The toolchain lives in `~/.realm` (or `$REALM_HOME`); `doctor` verifies it by
digest on every run.

## 3. Scaffold a project

```sh
realm patterns                     # the applications a project can be scaffolded from
realm patterns show review-workflow  # one pattern: its clause and what it leaves to you
realm project fixtures/accept.json --path '$.observed'   # one value, with its input digest
realm envelope new --capsule capsule.json --input fixtures/accept.json --job 1 \
  --realm gno.land/r/me/app --requester g1you --grant grant-1   # what this run was asked to do
realm pod run --envelope envelope.json --capsule capsule.json   # run it once, under limits
realm eval init                    # a rubric for this project, written before the work
realm eval                         # run it: a fresh project reads 0.00, and says why
realm init /tmp/quickstart         # the agreement starter
```

Observed (exit 0):

```text
created quickstart in /tmp/quickstart
package   gno.land/r/quickstart/quickstart
identities outsider=g103ycrh6ggcdwn7v3p47r3a63yl73k9sksfhjse, requester=g135r3sd5xll8623g52vjpqhlwns5vg9caz0me4k, worker=g1c5y2zqkzk45x5g2756k6ypkrcadkxjd7wcjs8n
keybase   /tmp/quickstart/.realm/keybase (0o700)
the mnemonics were generated, used, and discarded; nothing printed them

next:
  cd /tmp/quickstart
  realm test
  realm dev
```

Your addresses will differ: each `init` generates new identities, and the
mnemonics are never written to disk, printed, or passed as arguments.

## 4. Run the four gates

```sh
cd /tmp/quickstart
realm test
```

Observed (exit 0):

```text
GATE format  PASS (exit 0, 0.07s)
GATE lint    PASS (exit 0, 2.84s)
GATE unit    PASS (exit 0, 2.27s)
GATE chain   PASS (exit 0, 7.93s)
GATES 4/4
keybase /tmp/quickstart/.realm/keybase
build record: /tmp/quickstart/.realm/build-record.json
note: this project is not a git repository, so the record names no commit
```

The chain step starts its own disposable node, opens one job, has the named
worker fulfill it, then has an outsider try to fulfill a second job. The record
holds both reads:

```text
request-opened True requester opened a job naming the worker
acceptance     True {"worker": "submitted", "state": "accepted", "observed": "42"}
rejection      True {"refused": true, "state": "pending"}
```

## 5. What the build record holds

```sh
python3 -c "import json; print(sorted(json.load(open('.realm/build-record.json'))))"
```

```text
['gates', 'git_commit', 'keybase', 'package', 'project', 'source', 'steps', 'timestamp', 'toolchain', 'toolkit']
```

`toolchain` is the release, the source commit and the four binary digests;
`source` is a sha256 per project file; `steps` carries each step's exit code,
duration and, for the chain step, the case reads. Commit the project to git and
`git_commit` names the commit the record was built from.

## 6. Break something, then replay it

```sh
printf 'package quickstart\n\nthis is not gno\n' > broken.gno
realm test
```

Observed (exit 1): the first step fails, the rest are not run, and a replay
bundle is written.

```text
GATE format  FAIL (exit 1, 0.08s)
first failure, so the remaining steps were not run:
  broken.gno:3:1: expected declaration, found this
replay bundle: /tmp/quickstart/.realm/bundles/20261215T185726Z-format.json
GATES 0/4
```

```sh
realm replay
rm broken.gno
```

Observed (exit 0):

```json
{
  "replayed": "/tmp/quickstart/.realm/bundles/20261215T185726Z-format.json",
  "step": "format",
  "recorded_exit": 1,
  "exit": 1,
  "reproduced": true
}
```

Edit a source file and replay the same bundle and it refuses with exit **3**,
because the sources no longer hash the same: a failure reproduced against
different code says nothing about the original.

## 7. Check a capsule, then watch a job

```sh
realm capsule validate capsule.json
```

Observed (exit 0):

```json
{
  "ok": true,
  "manifest": "capsule.json",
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

A manifest that sets `transaction_authority`, `custody` or `allow_unpinned` exits
**1** with the offending field named. Working and failing manifests to try:
[`skills/agent-permissions/examples/`](skills/agent-permissions/examples/).

To watch a job, start the node in one terminal:

```sh
realm dev
```

and in another, watch an id. A fresh node has no jobs, so the first read says so
and exits **1** rather than waiting for something that will never exist:

```sh
realm job await --id 1 --timeout 3
```

```json
{
  "ok": false,
  "id": "1",
  "outcome": "read_error",
  "error": "the realm has no job 1"
}
```

Once a job exists — the chain step opens one, and `worker.py` in the project can
fulfill it — the same command prints each state as it changes: exit **0** on
`accepted` or `rejected`, **2** if your timeout expires first, **1** on a read
error. A client timeout is not realm expiry, and the command never sends a
transaction. How to drive one by hand is in
[`skills/pod-operations`](skills/pod-operations/).

## Where the limits are

Local only. No deployment, no TEE, no real funds, and no claim that these realms
are safe to expose. [TRUST.md](TRUST.md) says exactly what a digest, a signature,
a capsule and a build record do and do not prove.
