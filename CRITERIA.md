# Local realm AI feasibility criteria

Written before implementation. Scope: disposable local tests only, not a
production system or a public-chain deployment. Each result requires the actual
command and observed output. An unavailable dependency is blocked, not passed.

## Pinned environment

- Record the Gno release, binary or source provenance, tool versions, local
  chain identity, and commands needed to reproduce the tests. Verify downloaded
  artifacts before execution.
- One documented command runs the applicable offline checks. No secret or
  provider key belongs in this repository, test data, command line, or logs.

## In-VM model inference

- A small, explicitly labelled fixed-point linear classifier executes in the
  pinned Gno VM. Independently calculated golden vectors include: zero input
  gives -262144, input `[1024,0,0,0,0,0,0,0]` gives 786432, the zero-threshold
  case is classified correctly, and out-of-range input is rejected.
- The result comes from the actual Gno test entry point, not a Go reimplementation.
  Record runtime metrics or explicitly report if the available test mode does
  not expose gas. This is a synthetic classifier, not a trained language model
  or a claim about useful model quality or production performance.

## Realm-to-worker workflow

- On a real local chain, a committed request becomes visible through a query;
  a labelled fixture worker supplies a result in a separate transaction; a
  subsequent chain read shows exactly one accepted result.
- An unauthorized or wrong-request fulfillment is rejected and a subsequent
  state read is unchanged. A duplicate accepted result cannot cause a second
  transition. Explicitly report whether a timeout or other failure path was
  tested.
- Mocked external data and mock inference must be labelled. A local-chain
  fixture demonstrates the integration boundary, not a live AI service,
  freshness, source truth, TEE, or production security.

## Live-provider AI test

- Only after a key is securely available, call the owner's selected OpenRouter
  or Nebius provider using an explicitly named model and a non-sensitive,
  public test prompt. Do not put the key in arguments, logs, committed files,
  chain state, or chat.
- Demonstrate a real response, validate the response schema and preserve
  refusal, error, and timeout as separate outcomes. Report provider, model,
  elapsed time and actual usage when available. No claimed AI success before
  an actual provider response is observed.
- A real-provider result is not proof of source freshness, truth, on-chain
  inference, attestation, or suitability for financial action.

## Final reporting

List exact commands, toolchain versions, outputs and measured timings, plus
all blocked or failed criteria. Public networks, real funds, model-quality
benchmarks, security review, and production readiness remain out of scope.
