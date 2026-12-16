# Local AI feasibility lab

This is disposable test code, not a production gateway. Authorization is partial:
the original `gateway/` realm accepts a submission from any caller, while
`evidence_gateway/evidence.gno` refuses a fulfillment that is not signed by the
named fulfiller (`panic("unauthorized fulfiller")`) and `live_gateway` does not
check the signer. Do not deploy any of these realms publicly. The original
fixture worker uses neither a model nor external data.

## Developer toolkit: `realm`

`bin/realm` (Python 3.10+, no third-party packages) wraps the pinned toolchain and
a project directory. Twelve commands:

| Command | What it does |
| --- | --- |
| `realm init <dir> [--pattern <key>]` | scaffold a project: realm, tests, worker, capsule, fixtures, and a private keybase |
| `realm patterns [show] <key>` | list the application patterns, or show one pattern's clause and the decisions it leaves to you |
| `realm doctor` | report the runtime, the pinned toolchain (by digest), the keybase and its mode, the RPC port, the chain identity |
| `realm dev [--check]` | start the disposable local node and gnoweb on this project, or check that it starts |
| `realm test` | format check, lint, realm unit tests, then the chain assertions; writes the build record |
| `realm replay [bundle]` | re-run a recorded failure, refusing when the sources changed |
| `realm job await --id <n>` | watch a job to a terminal state without sending a transaction |
| `realm capsule validate <manifest>` | check an Agent Capsule manifest against the schema and the allowlist |
| `realm project <file> --path <path>` | select one value out of JSON bytes: closed path language, bounded input, and the input digest in every answer |
| `realm envelope new\|validate\|bind` | build the canonical envelope for one invocation, check it against the capsule, and bind a result back to it |
| `realm pod run` | run that invocation once in an isolated local process, with the limits enforced and the isolation recorded |
| `realm eval [init\|run] [dir]` | scaffold a rubric for your own project, then run it: a check passes only with a read behind it, and the score carries the source digest |

`realm eval` is the command this project grades itself with, handed to you. A
scaffolded project reads `0.00` until it earns more, and a criterion with no check
scores nothing however confidently anyone asserts it. That is deliberate: an
evaluation that can be satisfied without doing the work is decoration.

Two minutes from clone to a passing test, on a machine with Python 3 and network
access:

```sh
git clone <this repository> realm-ai-lab
cd realm-ai-lab
export PATH="$PWD/bin:$PATH"       # so `realm` means this checkout
realm doctor --provision           # downloads the pinned v1.8.1 toolchain, verifies digests
realm init /tmp/demo               # scaffolds a project and three fresh test identities
cd /tmp/demo && realm test
```

Expected last lines: one `GATE <name> PASS (exit 0, <s>s)` per step, then
`GATES 4/4`. The build record lands at `.realm/build-record.json` in the project,
and a failing step writes a replay bundle under `.realm/bundles/`. Step by step
with the expected output of each command: [QUICKSTART.md](QUICKSTART.md). What a
digest, a signature and a capsule each do and do not prove:
[TRUST.md](TRUST.md). Runnable skill examples: [`skills/`](skills/).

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
measured on 2026-12-15; a clean clone then passed all six gates in the same
report (`../reports/2026-12-15-reproducible-and-composition.md`), and the clean
clone was rebuilt a second time for the toolkit gate
(`../reports/2026-12-15-toolkit.md`).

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
GitHub CLI could not verify release attestations, so a checksum from the same
release is not independent provenance of the publisher. A clean clone, a cold
provision and a full rebuild were tested on this host; a second machine has not
been. See the report at
`../reports/2026-12-14-local-ai-feasibility.md` and, for the rebuild reads,
`../reports/2026-12-15-reproducible-and-composition.md`.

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

`python3 evidence_worker.py --prepare [url ...]` fetches the feeds it is asked
for — a job names its own sources, so the list is not fixed — and saves each
snapshot plus the exact prompt under ignored `evidence/`. With no argument it
prepares the USGS 4.5-day feed. Every URL is checked against the compiled
allowlist before the fetch. The live command takes the snapshot digest list and
the prompt digest
(`--live <sha256[,sha256...]> <prompt_sha256>`) and makes **one paid request**;
run it only after owner approval of the exact prompt, snapshots and spending.
If a snapshot becomes stale, prepare another and get approval again. See
`../reports/2026-12-14-source-evidence-test.md` for the observed single-source
run and its limits, and `../reports/2026-12-15-citations-and-multisource.md`
for the citation and multi-source work. The disposable local chain is not a
durable public anchor.

## Authorization and lifecycle battery

`python3 run_evidence.py --fixture` also runs the authorization battery: it
generates a second disposable key, funds it from the public development
account, and proves the unauthorized, unknown, duplicate, late, expired,
canceled, disputed and relayed cases on chain, printing `CASES n/n`. Criteria
are in `AUTH_CRITERIA.md`; reads are in
`../reports/2026-12-15-authorization-battery.md`.

The realm API changed with that work. Each job is named:

- `Request(cur, key, sources, fulfiller, deadlineBlocks)` records the signer as
  requester and returns a job id. `key` is an idempotency key (empty for none).
  `sources` is a comma-separated list of 1 to 3 distinct feed URLs that must
  each match the compiled allowlist (host and path prefix); the clause is
  resolved by the realm rather than supplied by the caller.
- `Fulfill(cur, id, digests, generatedMillis, promptDigest, mode, expected,
  observed, citationCount, answerHex)` accepts only the named fulfiller before
  the deadline. `digests` is the comma-separated list of snapshot digests, one
  per requested source in request order, each 64 lowercase hex characters.
  `citationCount` must be between 1 and the source count.
- `Cancel(cur, id)` is requester-only; `Expire(cur, id)` works only after the
  deadline; `Render("")` returns the latest job and `Render("<id>")` a
  specific one, including `source_<n>` and `source_sha256_<n>` per source,
  `prompt_sha256` and `citation_count`.
- A realm creates a job as itself with `RequestFromRealm` (same arguments) and
  reads one with `Status(cur, id)`. The user entry points require a direct user
  call.

Citations are quote-anchored: the worker asks the model for `id` and `quote`
pairs, and rejects an answer whose quote is not an exact (whitespace-insensitive)
substring of the pinned snapshot for that source, whose id is unknown or
repeated, or that carries no citation. Rejected answers are never submitted.
Criteria are in `CITATION_CRITERIA.md`; the executable checks are in
`test_evidence_worker.py` and the `citation-quote-rejected-on-chain` battery
case. A present quote proves the pinned bytes contained that text. It does not
prove the quote supports the decision, or that the source is true, authoritative,
current or complete, and the worker that checks it is unauthenticated.

The worker is an **authorized relay**, not an attested one. Its signature proves which
key submitted a result, not which code produced it: this host exposes no confidential-computing
device, so no hardware attestation can be produced here, and `gno` v1.8.1 has no primitive for
verifying one in a realm. `reports/2026-12-16-tee-attestation-spike.md` records the reads behind
that sentence and what would change it.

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
