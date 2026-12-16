# Developer toolkit criteria (Phase 2)

Written before the code. Scope: the developer-facing toolkit named in `PRODUCT.md`
§3–4 and `MILESTONES.md` Phase 2. Local machines only; no deployment, no
provider call, no real funds. `CRITERIA.md`, `EVIDENCE_CRITERIA.md`,
`LIVE_CHAIN_CRITERIA.md`, `AUTH_CRITERIA.md`, `COMPOSE_CRITERIA.md`,
`ADAPTER_CRITERIA.md` and `CITATION_CRITERIA.md` stay as they are: this adds a
toolkit over the same primitives and does not weaken any guard in the realms.

The Phase 2 gate is the last item: a fresh clone on a clean machine reproduces
one acceptance and one rejection, `doctor` output is archived, and no step
depends on the author's environment. Everything before it exists to make that
checkable rather than asserted.

## A. CLI surface

- **A1.** One entry point, `realm`, exposes `init`, `doctor`, `dev`, `test`,
  `replay`, `job await` and `capsule validate`. `realm --help` lists exactly
  those seven and exits 0; an unknown subcommand exits non-zero with a message
  naming the known ones.
- **A2.** Every command prints a machine-readable result when asked
  (`--json` on `doctor`, `test`, `job await`) and a human summary otherwise.
  The JSON is one object, not a log with JSON in it.
- **A3.** `realm doctor` checks and reports: the runtime version, the pinned
  toolchain (binaries and source commit, by digest), whether a project keybase
  exists and its permission bits, whether the RPC port is free, and the chain
  identity it would use. It never broadcasts a transaction and never prints a
  key or mnemonic.
- **A4.** `realm doctor` exits 0 only when every check passes, 1 when a check
  fails, and 3 when it cannot observe (missing toolchain). A failed check names
  the remedy in one line.
- **A5.** `realm capsule validate <manifest>` checks the manifest schema, the
  declared capabilities against the allowlist, and the pinned runtime, and
  refuses a manifest that grants transaction authority or custody by default.
  It exits 0 on a valid manifest and 1 with the failing field on an invalid one.
- **A6.** `realm job await --id <n> --timeout <s>` polls a job and exits 0 on a
  terminal state, 2 on a client timeout, and 1 on a network or read error. The
  timeout message says a client timeout is not realm expiry, and the command
  never sends a transaction.

## B. Isolation

- **B1.** `realm init <dir>` creates the project directory, a keybase directory
  inside it with mode `0700`, and generates a fresh test identity whose mnemonic
  is never written to disk, printed to the terminal, or passed in argv.
- **B2.** Two `realm init` runs produce two different identities: no ambient
  account from the operator's environment is reused, and no path outside the
  project directory is read for keys.
- **B3.** Every command that touches a keybase names the file it used and
  refuses a home directory outside the project root.
- **B4.** `realm doctor` reports the keybase path and mode, and fails when the
  mode is looser than `0700`.

## C. Test, build record, replay

- **C1.** `realm test` runs, in order: gno format check, gno lint, the realm unit
  tests, and the project's chain assertions; it stops at the first failure,
  reports each step with its exit code, and exits non-zero if any step failed.
- **C2.** `realm test` writes a build record at `.realm/build-record.json`
  holding the toolchain pin (release, source commit, binary digests), the
  digests of the project's source files, the git commit when there is one, the
  timestamp, and each step's result.
- **C3.** The chain assertions reproduce one acceptance and one rejection: an
  authorized fulfillment changes state to accepted, and a fulfillment signed by
  another key is refused and leaves state unchanged. The record shows both.
- **C4.** On a failing step, `realm test` writes a replay bundle under
  `.realm/bundles/` with the step, the command, the exit code, the output and
  the source digests.
- **C5.** `realm replay <bundle>` re-runs the recorded step and exits 0 when the
  recorded outcome reproduces (including a recorded failure), 1 when it differs,
  and 3 when a pinned input digest no longer matches, so a replay against
  changed sources is refused rather than silently re-run.

## D. Starter

- **D1.** `realm init` scaffolds a project that a stranger can test: a realm
  with a `Render` view, realm unit tests, a worker, a capsule manifest, chain
  assertions, and a README that names the commands.
- **D2.** The scaffolded realm compiles, passes `gno test`, and passes `realm
  test` in a fresh directory with only the CLI and a provisioned toolchain.
- **D3.** The scaffolded realm has no model call, no network fetch, no secret,
  and no funds: it is a deterministic agreement that a named fulfiller reports
  against and the realm decides.
- **D4.** The scaffolded project does not copy this lab's packages: the module
  path is the project's own, and `realm test` in the scaffolded directory never
  imports `realm-ai-lab`.

## E. Skills

- **E1.** Four skills are shipped: `agent-capsules`, `agent-permissions`,
  `pod-operations`, `keeper-scheduling`. Each names its pinned reference, one
  working example, one failing example, and the command and observed output
  that settle it.
- **E2.** The working and failing examples in each skill are files in the
  repository, and the command each skill publishes produces the output it
  shows. A skill whose example cannot be run is a failed criterion.
- **E3.** `agent-permissions` demonstrates the refusal: a manifest that grants
  transaction authority is rejected by `realm capsule validate`, and the same
  manifest with that field removed is accepted.
- **E4.** `keeper-scheduling` uses the scheduling policy that exists
  (`scheduler.py`) rather than describing an unimplemented daemon.

## F. Documentation

- **F1.** `README.md` names the seven commands, the two-minute path from clone to
  a passing `realm test`, and where the build record lands.
- **F2.** `QUICKSTART.md` is a single path an operator can follow on a clean
  machine, with the exact commands and the expected output of each.
- **F3.** `TRUST.md` states what a signature, a digest, a capsule and a build
  record each prove and do not prove, and repeats that nothing here is
  deployed, audited, or a TEE.

## G. The Phase 2 gate

- **G1.** From a fresh clone with only Python 3 and network access, `realm
  doctor` provisions nothing but reports what is missing, and the documented
  two-command path followed literally produces `GATES n/n`, a build record and
  one acceptance and one rejection in the record.
- **G2.** `realm doctor --json` output is archived in the run's evidence with the
  build record, and the whole path is reproducible on a second clean directory
  without the operator's keybase, shell profile or environment variables.

## H. The instrument

- **H1.** (added 2026-12-16, when the evaluation runner became this repository's
  own rather than a copied module) The runner's rules have a read of their own,
  because every other verdict here is one it handed down: a check that prints
  nothing cannot pass, exit 3 is blocked rather than failed, a timed-out check's
  process group is killed so the port it started is free afterwards, a failing
  health gate voids the run (exit 3, no results, no score), an adjudication moves
  a blocked criterion and is refused on a fail, and a malformed rubric exits 2
  instead of grading. `eval/runner_contract.py` exercises each of those cases and
  prints `RUNNER 7/7`. No chain, no network, no Node.
