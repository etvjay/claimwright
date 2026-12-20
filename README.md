# Claimwright

**CI for claims.** A criterion passes only with a read, the read is pinned to a digest recomputed
from the artefact at read time, and a verdict can never outlive the thing it graded.

Gno paused its bounty programme because reviewing AI-written submissions cost more than the
submissions were worth, and its own approval oracle treats a crashed verifier as a verdict: a Go
panic exits 2, exit 2 is a rejection, and that hash is retired for good. Both failures share a cause
— a review has three outcomes and the tooling has two. `blocked`, meaning "could not obtain
evidence", is the third.

This repository is that instrument, plus the realm toolkit it grades. One appended line in a graded
file stales **109 of the 137 criteria** — every criterion whose check resolves a collected read — and
a clone's grade falls to **18.09**; with no graded change it stales none. That number is itself a
read: [`eval/stale.py`](eval/stale.py) grades a clone twice, with one line appended between, and
criterion CL13 fails when this sentence stops quoting the measurement. On a hosted runner that had
never seen this machine, a clone provisions, gates and grades itself at **99.69/100** — one criterion
blocked, because it reads the lab record this repository does not ship.

Toolkit v1.2.1. The agreement pattern is live on the Gno testnet. Mainnet packages were submitted
but are not verified active. The toolkit is unaudited, does not run in a TEE, and has no users yet.
See [TRUST.md](TRUST.md) for the limits.

## Two minutes from clone to a passing test

On a machine with Python 3 and network access:

```sh
git clone https://github.com/etvjay/claimwright.git
cd claimwright
export PATH="$PWD/bin:$PATH"       # so `realm` means this checkout
realm doctor --provision           # downloads the pinned v1.9.0 toolchain, verifies digests
realm init /tmp/demo               # scaffolds a project and three fresh test identities
cd /tmp/demo && realm test
```

Expected last lines: one `GATE <name> PASS (exit 0, <s>s)` per step, then `GATES 4/4`. The build
record lands at `.realm/build-record.json` in the project, and a failing step writes a replay
bundle under `.realm/bundles/`. Step by step, with the expected output of each command:
[QUICKSTART.md](QUICKSTART.md). What a digest, a signature and a capsule each do and do not
prove: [TRUST.md](TRUST.md).

To use the npm CLI from a local tarball, see the [Claimwright CLI guide](packages/cli/README.md).
For a compatible agent client, copy the whole [`skills/claimwright/`](skills/claimwright/)
directory to its skills location. The [Claimwright skill](skills/claimwright/SKILL.md) takes
the agent from starter selection to local proof and an unsigned deployment plan.
The [other toolkit skills](skills/) cover individual features.

## What the toolkit has

`bin/realm` is Python 3.10+ with no third-party packages, and wraps the pinned toolchain and a
project directory. Fourteen commands:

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
| `realm verify --capsule <manifest> [--envelope <file>]` | print the three digests that name a capsule, a run and the policy it ran under, and say which of them the chain records |
| `realm project <file> --path <path>` | select one value out of JSON bytes: closed path language, bounded input, and the input digest in every answer |
| `realm envelope new\|validate\|bind` | build the canonical envelope for one invocation, check it against the capsule, and bind a result back to it |
| `realm pod run` | run that invocation once in an isolated local process, with the limits enforced and the isolation recorded |
| `realm eval [init\|run] [dir]` | scaffold a rubric for your own project, then run it: a check passes only with a read behind it, and the score carries the source digest |
| `realm deploy [--network onyx\|mainnet] [--broadcast]` | publish the project's libraries and its realm to a chain that already exists; prints the plan and its price, and signs nothing without `--broadcast` |

## The demo

[`demo/run.sh`](demo/run.sh) runs the whole story against a disposable local chain in about thirty
seconds: the environment, a project scaffolded from the catalogue, its four gates with a request, a
worker, an accepted result and a rejected one, the evidence battery case by case, and a bundle left
behind by a failure introduced on purpose. Its transcript is committed beside it at
[`demo/transcript.txt`](demo/transcript.txt), and the same script runs in the eval, so the transcript
in the report is generated rather than typed.

There is also a recording of that run, [`demo/demo.mp4`](demo/demo.mp4) (33 s, 225 KB) with a still
at [`demo/demo.poster.png`](demo/demo.poster.png). It is not an animation of the transcript: the
demo runs in a terminal and the output is captured a few times a second, so what plays is the run's
own output at the pace it produced it. [`eval/record_demo.py`](eval/record_demo.py) makes it, and no
check in this repository can watch it — the claim is the one thing here you verify with your eyes.

## Publishing it, if you decide to

`realm deploy` publishes each library the project's workspace names and then the realm itself, one
`addpkg` transaction each, signed by the keybase `realm init` made. The list comes from the
project's own `gnowork.toml`: a second list in the command would drift the moment the template
gained a library. Without `--broadcast` it prints the plan,
the byte count and the price, and signs nothing; the staged directories stay, so the commands it
prints can be run as they are.

Two rules are enforced rather than documented. The path defaults to the account's own namespace,
`gno.land/r/<your g1 address>/…`, because every account owns that one and a named namespace has to
be registered on chain first — `--as-declared` opts in to a name you have already registered. And
`--network mainnet` refuses to broadcast unless `REALM_MAINNET_OK=1` is in the environment: the
testnet is where this path is exercised, and mainnet stays a decision rather than a flag.

A deploy costs gas plus a storage deposit of 100 ugnot per byte. The agreement pattern is now six
packages and about 33 KB, so the plan reads 3.654 GNOT, almost all of it deposit. The same plan
deployed when the pattern carried two libraries read 1.2 GNOT; the difference is the three
libraries it now ships and the tests that go with them, not a change in the rate card. The command reads the signer's
balance first, funds nothing itself on a public network, and refuses with the faucet URL when the
balance is short.

The agreement template is deployed the same way on the current testnet, `onyx-1`, twice. The current
instance is
[`gno.land/r/g10u86pxes0h8h5mvxxjykxl0cl0nf3qnvwg5cmr/agreement_v2`](https://onyx.testnets.gno.land/r/g10u86pxes0h8h5mvxxjykxl0cl0nf3qnvwg5cmr/agreement_v2),
published in two `addpkg` transactions (heights 1934074 and 1934084, for `grants` and the realm) that
reference the four libraries already under the same address: a Gno package cannot be replaced, so a
second publish passes `--libs` with what still needs adding, and the staged realm's imports point at
the libraries that exist. [`eval/deployments.json`](eval/deployments.json) is the record. Two of
those libraries were created by a run that stopped at `evidence` before it could write a record, so
the record says "height not captured" and names the reason rather than a number it does not have.

One job has run on that instance through all three authorities and three keys: `g10u86px…` opened it
and later contested it, `g1tj5x0…` was the named fulfiller and delegated, `g17p6n3…` reported as the
delegate, the countersignature decided, and the named adjudicator dismissed the contest. Heights
1934110 to 1934115; the realm reads back `state=accepted`, `report=executed 1/1`,
`contest=resolved dismissed`.

The first instance,
[`…/agreement`](https://onyx.testnets.gno.land/r/g10u86pxes0h8h5mvxxjykxl0cl0nf3qnvwg5cmr/agreement),
is still on chain in three transactions (heights 1931594/1931607/1931615) and still answers its own
view. It predates the delegation, countersignature and contest states, and the page says so. Two jobs
ran on it, both opened by `g17p6n3…`, an address that is not the deployer's, and closed by the
fulfiller each named. One of them also records what the realm did when an address that was not the
named fulfiller tried to close it: it panicked with `unauthorized fulfiller` and the job stayed where
it was. Both are scaffolded template instances rather than products with users.

## Read the report without cloning

<https://etvjay.github.io/claimwright/> is this repository's report as one page: the grade, every
group and its criteria, the commands, and the tree digest the numbers were collected from. The page
is generated by `eval/site.py` from `eval/report.json` and committed to `docs/`, so the hosted copy
is checkable against `eval/reads/` rather than asserted. It separates the local checks from the
public testnet deployment.

## Grade your own work

`realm eval` is the command this project grades itself with, handed to you. A scaffolded project
reads `0.00` until it earns more, and a criterion with no check scores nothing however
confidently anyone asserts it. That is deliberate: an evaluation that can be satisfied without
doing the work is decoration.

This repository is graded the same way. [`eval/criteria.json`](eval/criteria.json) holds 137
criteria in 10 weighted groups, every one written before the code and every one settled by a
literal line from a collected read: [eval/README.md](eval/README.md) explains the rule and
[`eval/report.md`](eval/report.md) is the current report. The runner is
[`eval/run.py`](eval/run.py), this project's own, standard library only; its own rules are tested
by [`eval/runner_contract.py`](eval/runner_contract.py) rather than assumed. One criterion, CL5,
grades the lab's process rather than the product and reads reports that are not shipped here; a
clone of this repository alone reads it as `blocked`, so a fresh clone reproduces 136 of the 137
criteria — the 100.00 the report records in the lab and the 136-pass/1-blocked a hosted runner
reads differ by exactly that one criterion, not by a rounding. CI runs the same sequence on a
hosted runner for every push. To reproduce a grade, from the repository root:

```sh
python3 setup.py            # downloads v1.9.0 binaries, verifies digests, pins gno-src
python3 verify.py           # unit tests, realm tests, lint, both fixtures, evidence battery
cd eval
python3 collect.py --rebuild     # writes reads/*.txt for HEAD and proves a clean clone gates
python3 run.py --strict          # report.json and report.md beside the criteria
```

`setup.py --check` verifies an existing toolchain without downloading anything. `verify.py`
prints one `GATE <name> PASS|FAIL` line per gate and `GATES n/n`. The runners need Python 3, port
36657 free, and a toolchain at `$REALM_HOME/toolchain/gno-v1.9.0` (`~/.realm` unless you set
`REALM_HOME`), which `setup.py` provisions. It is deliberately not inside the repository: a
`gnowork.toml` at the repository root makes `gnodev` treat that root as a workspace, and a
toolchain stored in the checkout makes it walk the vendored upstream source. They import the
upstream **public** development
account into a temporary keybase and destroy that keybase afterwards. Everything binds to
localhost. Never put a real wallet or provider key in this keybase.

## Authorization, in one paragraph

Authorization in the realms here is partial and stated per realm. The original `gateway/` realm
accepts a submission from any caller; `evidence_gateway/evidence.gno` refuses a fulfillment that
is not signed by the named fulfiller (`panic("unauthorized fulfiller")`); `live_gateway` does
not check the signer. Do not deploy any of these realms publicly. The worker is an
**authorized relay**, not an attested one: its signature proves which key submitted a result, not
which code produced it. This host exposes no confidential-computing device, so no hardware
attestation can be produced here, and `gno` v1.9.0 has no primitive for verifying one in a realm.

A present signature, digest or quote does not prove the thing a reader might want: a quote shows
the pinned bytes contained that text, not that the text supports the decision, or that the source
is true, current or complete; and the worker that checks it is unauthenticated. Each capability
below says which of these it does and does not prove.

The agreement pattern answers three authorisation questions rather than one, and each answer is a
library with its own refusals: who may act in the fulfiller's place (`libs/grants` — a scope with an
expiry and a revocation), how many named countersigners a delegated report needs (`libs/approvals` —
n-of-m, and consent can be withdrawn until the threshold is met), and what happens when either party
says the decision was wrong (`libs/disputes` — one adjudicator, a deadline, and `undecided` as its
own outcome rather than a silent rejection). The named fulfiller still decides alone in one
transaction, so nothing already written about this pattern changed meaning.

None of the three is attestation. A grant says the granter's key authorised the subject; it cannot
say the subject ran the code it claims to be. A countersignature says a key agreed; it cannot say the
key's owner read the report. `finance_ledger` lets a capsule propose a payment by recording the
manifest digest and the envelope digest, and the realm cannot verify either: what it can do is refuse
a replay of one envelope and keep the signer as the accountable party. `realm verify` prints those
two beside the model-policy digest the chain deliberately does not record, and says which is which.

## The lab this came out of

This toolkit was built inside a feasibility lab: does a realm-to-model flow, an authorization
lifecycle, and source-backed evidence hold up on a disposable local chain? The answer, its
limits, and the work that got there live in the lab's own record — reports, decisions and
handoffs — which is not shipped with this repository. What is shipped is the code those
experiments produced, the criteria written before each step, and the collected reads behind every
criterion.

### Realm-to-model experiment

The key-free rehearsal starts a disposable local chain and uses a labelled fixture:

```sh
python3 -m unittest -v test_live_worker
python3 run_live_chain.py --fixture
```

`run_live_chain.py --live` sends **one paid request** to OpenRouter, reading an existing
credential from a `.env` file path you pass, without printing it. It is local test code tied to
one environment, not a general credential workflow. The realm's prompt goes to the model and the
response is submitted in a later transaction as hex-encoded UTF-8. The request limits output and
provider prices; it does not prove a server-side cap. The test does not verify source truth,
provider authorship, attestation, or access control.

### Source-backed evidence, and the job lifecycle

```sh
python3 -m unittest -v test_evidence_worker
python3 run_evidence.py --fixture
```

`python3 evidence_worker.py --prepare [url ...]` fetches the feeds it is asked for — a job names
its own sources, so the list is not fixed — and saves each snapshot plus the exact prompt under
ignored `evidence/`. With no argument it prepares the USGS 4.5-day feed. Every URL is checked
against the compiled allowlist before the fetch. The live command takes the snapshot digest list
and the prompt digest (`--live <sha256[,sha256...]> <prompt_sha256>`) and makes **one paid
request**; run it only after approval of the exact prompt, snapshots and spending.

`python3 run_evidence.py --fixture` also runs the authorization battery: it generates a second
disposable key, funds it from the public development account, and proves the unauthorized,
unknown, duplicate, late, expired, canceled, disputed and relayed cases on chain, printing
`CASES n/n`. Criteria are in [AUTH_CRITERIA.md](AUTH_CRITERIA.md).

The realm API, as it now stands:

- `Request(cur, key, sources, fulfiller, deadlineBlocks)` records the signer as requester and
  returns a job id. `key` is an idempotency key (empty for none). `sources` is a comma-separated
  list of 1 to 3 distinct feed URLs that must each match the compiled allowlist (host and path
  prefix); the clause is resolved by the realm rather than supplied by the caller.
- `Fulfill(cur, id, digests, generatedMillis, promptDigest, mode, expected, observed,
  citationCount, answerHex)` accepts only the named fulfiller before the deadline. `digests` is
  the comma-separated list of snapshot digests, one per requested source in request order, each
  64 lowercase hex characters. `citationCount` must be between 1 and the source count.
- `Cancel(cur, id)` is requester-only; `Expire(cur, id)` works only after the deadline;
  `Render("")` returns the latest job and `Render("<id>")` a specific one, including `source_<n>`
  and `source_sha256_<n>` per source, `prompt_sha256` and `citation_count`.
- A realm creates a job as itself with `RequestFromRealm` (same arguments) and reads one with
  `Status(cur, id)`. The user entry points require a direct user call.

Citations are quote-anchored: the worker asks the model for `id` and `quote` pairs, and rejects
an answer whose quote is not an exact (whitespace-insensitive) substring of the pinned snapshot
for that source, whose id is unknown or repeated, or that carries no citation. Rejected answers
are never submitted. Criteria are in [CITATION_CRITERIA.md](CITATION_CRITERIA.md); the executable
checks are in `test_evidence_worker.py` and the `citation-quote-rejected-on-chain` battery case.

`scheduler.py` holds the window policy (`window_id`, `plan`) and prints a decision for a given
interval and set of existing keys:

```sh
python3 scheduler.py --interval 60 --existing 29955560
```

### Optional paid OpenRouter probe

Create a fresh, dedicated non-management OpenRouter API key with a **$1 lifetime limit, no
reset**, and include BYOK usage in its limit. Do not use it concurrently. Use OpenRouter credits
rather than external BYOK credentials. Run in your own terminal:

```sh
python3 openrouter_probe.py
```

Enter the key at the hidden prompt, never in chat, a file, a command argument, or a log. The
probe checks the key limit before sending exactly one fixed public prompt to
`openai/gpt-4.1-nano`, caps output at 64 tokens and filters provider prices. It makes no automatic
retries; a timeout or network error can still leave the charge unknown. To exercise it without a
key or network: `python3 -m unittest -v test_openrouter_probe`.

## Layout

| Path | What is there |
| --- | --- |
| `bin/realm`, `realm/` | the toolkit: commands, scaffold templates, pinned toolchain provisioner |
| `realm/templates/<pattern>/` | five application patterns, each a project that passes its own four gates |
| `skills/` | the Claimwright workflow and feature-specific skills with runnable examples |
| `evidence_gateway/`, `live_gateway/`, `gateway/` | the realms the lab tested, with their chain assertions |
| `eval/` | the rubric, the reads, the runner, and the report it writes |
| `*_CRITERIA.md` | each area's criteria, written before the code |
| `setup.py`, `verify.py` | pinned toolchain provisioner, and the gate runner |

## License

MIT, in [LICENSE](LICENSE). The pinned Gno toolchain that `setup.py` downloads is not part of this
repository and carries its own license.
