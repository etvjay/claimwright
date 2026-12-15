# Local AI feasibility lab

This is disposable test code, not a production gateway. None of the realms has
authorization; any caller can submit a result. The original fixture worker
uses neither a model nor external data. Do not deploy these realms publicly.

## Run

On a clean clone, provision the pinned toolchain and run every gate:

```sh
git clone <this repository> realm-ai-lab
cd realm-ai-lab
python3 setup.py        # downloads v1.8.1 binaries, verifies digests, pins gno-src
python3 verify.py       # unit tests, realm tests, lint, both fixtures, evidence battery
```

`setup.py --check` verifies an existing toolchain without downloading anything.
`verify.py` prints one `GATE <name> PASS|FAIL` line per gate and `GATES n/n`.
A cold provision (binaries plus source) took 16 seconds and 345 MB when
measured on 2026-12-15; a clean clone then passed all six gates.

The runners require Python 3, port 36657 free, and the binaries under
`.tools/`. They import the upstream **public** development account into a
temporary keybase and destroy that keybase after the test. Everything binds to
localhost. Never put a real wallet or provider key in this keybase.

## Original offline fixtures

```sh
cd /root/gno/realm-ai-lab
python3 run_offline.py
```

The runner requires Python 3, port 36657 free, Gno v1.8.1 Linux amd64
`gno`, `gnokey` and `gnodev` binaries in `.tools/`, and its source checkout in
`.tools/gno-src` at `296f29ac3a70e2110bdc84c0975aa43625b31132`.
The runner imports the upstream **public** development account into a
temporary keybase and destroys that temporary keybase after the test. It binds
only to localhost. Never put a real wallet or provider key in this keybase.

The prepared release binaries passed the release checksum file. The installed
GitHub CLI could not verify release attestations. A clean-clone setup and
rebuild have not been tested. See the report at
`../reports/2026-12-14-local-ai-feasibility.md`.

The in-VM classifier is synthetic fixed-point arithmetic, not a trained model.
The offline runner makes no public-network or paid call. The live integration
test below is separate; live timeout and unauthorized-signer tests remain
unperformed.

## Realm-to-model experiment

The key-free rehearsal starts a disposable local chain and uses a labelled
fixture:

```sh
cd /root/gno/realm-ai-lab
python3 -m unittest -v test_live_worker
python3 run_live_chain.py --fixture
```

The following command sends **one paid request** to OpenRouter. Run it only
with the owner's approval. It reads an existing credential from
`/root/apart/.env` without printing it. It is local test code tied to this
environment, not a general credential workflow.

```sh
python3 run_live_chain.py --live
```

The realm's actual prompt is sent to the model, and the model's response is
submitted in a later transaction as hex-encoded UTF-8. The key used in the
observed test had a $50 server-side limit, not a $1 limit. The request limits
output and provider prices; it does not prove a $1 server-side cap. The test
does not verify source truth, provider authorship, attestation, or access
control. No live data source is queried.

## Source-backed evidence experiment

Run the key-free fixture checks:

```sh
cd /root/gno/realm-ai-lab
python3 -m unittest -v test_evidence_worker
python3 run_evidence.py --fixture
```

`python3 evidence_worker.py --prepare` fetches a public USGS feed and saves
the snapshot and exact prompt under ignored `evidence/`. The live command
requires those hashes and makes **one paid request**; run it only after owner
approval of the exact prompt, snapshot and spending. If the snapshot becomes
stale, prepare another and get approval again. See
`../reports/2026-12-14-source-evidence-test.md` for the observed run and
its limits. The disposable local chain is not a durable public anchor.

## Authorization and lifecycle battery

`python3 run_evidence.py --fixture` also runs the authorization battery: it
generates a second disposable key, funds it from the public development
account, and proves the unauthorized, unknown, duplicate, late, expired,
canceled, disputed and relayed cases on chain, printing `CASES n/n`. Criteria
are in `AUTH_CRITERIA.md`; reads are in
`../reports/2026-12-15-authorization-battery.md`.

The realm API changed with that work. Each job is named:
`Request(cur, key, source, fulfiller, deadlineBlocks)` records the signer as
requester and returns a job id; `key` is an idempotency key (empty for none)
and `source` must be in the compiled allowlist, whose clause is resolved by the
realm rather than supplied by the caller. `Fulfill(cur, id, ...)` accepts only
the named fulfiller address before the deadline; `Cancel(cur, id)` is
requester-only; `Expire(cur, id)` works only after the deadline;
`Render("")` returns the latest job and `Render("<id>")` a specific one. A
realm creates a job as itself with `RequestFromRealm` and reads one with
`Status(cur, id)`. The user entry points require a direct user call.

`scheduler.py` holds the window policy (`window_id`, `plan`) and prints a
decision for a given interval and set of existing keys:

```sh
python3 scheduler.py --interval 60 --existing 29955560
```

## Optional paid OpenRouter probe

Do not run without the owner's approval for the specific paid test. Create a
fresh, dedicated non-management OpenRouter API key with a **$1 lifetime limit,
no reset**, and include BYOK usage in its limit. Do not use it concurrently.
Use OpenRouter credits rather than external BYOK credentials. Run in your own
terminal:

```sh
cd /root/gno/realm-ai-lab
python3 openrouter_probe.py
```

Enter the key at the hidden prompt, never in chat, an environment file, a
command argument, or a log. The probe checks the key limit before sending
exactly one fixed public prompt to `openai/gpt-4.1-nano`, caps output at 64
tokens and filters provider prices. It makes no automatic retries. A timeout
or network error can still leave the charge unknown. It is an independent
off-chain connectivity probe, not a live realm-to-model flow.

To exercise the probe without a key or network:

```sh
python3 -m unittest -v test_openrouter_probe
```
