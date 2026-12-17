# Realm AI criteria — denial and isolation (M8)

M8's sentence from the approved plan: *"the scoped MCP demo shows a permitted action succeeding and an
out-of-scope action denied, with the denial and the policy that produced it visible in the pod result;
pod container mode exists as a second mode with its own honest enforced/not-enforced list; nothing in
the tree claims attestation."*

These criteria were written into this file after the first implementation pass in the same block. The
statements come from the milestone sentence; the file landing second is a deviation from "criteria
before code" and is recorded here rather than smoothed over.

**The rule that matters most: a control is claimed only where a worker was stopped by it and the
stop is visible in the result.** A list of things a container "should" do is a description; a test
that writes to `/etc` and reads `Read-only file system` off stderr is evidence.

---

## D1 — A tool the capsule names runs, and the call is recorded

- **Statement.** A tool named in `capabilities.tools` executes through the broker and leaves an
  `allowed` line in the tool log.
- **Read.** `reads/unit.txt` → `test_the_scoped_mcp_demo_shows_one_allowed_and_one_denied_call`;
  `mcp-demo.json` shows `"permitted": true`.
- **Refusal.** A tool the capsule does not name returns `{"ok": false, "denied": …}` rather than an
  exception, so the caller can report it without unwinding the run.

## D2 — An out-of-scope call is denied, with the rule that denied it

- **Statement.** A call to a tool outside `capabilities.tools` returns JSON-RPC error `-32001` whose
  `data` names the tool, the rule (`not named in capabilities.tools`) and the policy digest.
- **Read.** the same demo test: `result["tools"]["denials"][0]` carries tool `fixture:read` and that
  rule; `mcp-demo.json` carries the same denial from the client side.
- **Refusal.** A tool that is not in the broker's registry at all is denied with a different rule
  (`no such tool exists in the broker's registry`), because "you may not" and "there is no such
  thing" are different sentences.

## D3 — Discovery shows only what is permitted

- **Statement.** `tools/list` returns the permitted tools and nothing else. A client cannot enumerate
  what it may not call.
- **Read.** the demo test asserts `tools_listed == ["text:upper"]` while the registry holds two
  tools.

## D4 — The denial is in the pod result, not only in the worker's output

- **Statement.** `pod-result.json` carries a `tools` block with the counts, every denial and the
  policy digest; `tool-policy.json` sits beside it as the policy that decided.
- **Read.** the demo test asserts `tools.allowed == 1`, `tools.denied == 1`,
  `tools.policy_digest == tools.policy_from_manifest(manifest)["digest"]`.
- **Refusal.** A skipped or unreadable log yields zeros and no denials rather than an error: a run
  that called no tools is not a failure.

## D5 — Container mode enforces more, and states exactly how much

- **Statement.** `--mode container` runs the worker with a read-only root, no network namespace,
  memory and pid limits, and three mounts; its result carries its own `ENFORCED_CONTAINER` and
  `NOT_ENFORCED_CONTAINER` lists.
- **Read.** `test_container_mode_enforces_what_it_says_and_claims_nothing_more` (lists differ from
  the local mode's and the result's `mode` is `container`), plus
  `test_container_mode_stops_a_write_and_a_connection`, which reads `Read-only file system` and
  `Network is unreachable` off the worker's stderr.
- **Refusal.** An unknown mode is refused by name before anything runs.

## D6 — Nothing claims attestation

- **Statement.** No document, result or list in this tree says the pod or its container is attested.
  Both modes name attestation in `not_enforced`; `CL10` keeps scanning the tree.
- **Read.** `reads/gates.txt` → `CL10` pass; `pod-result.json`'s `not_enforced` contains
  `attestation of any kind` in both modes.
- **Refusal.** The criterion fails if any `not_enforced` list drops attestation, because that is how
  a claim would be made without anyone deciding to make it.

## D7 — A third mode removes the doors inside the container

- **Statement.** `--mode broker-only` runs the entry point through `broker_runner.py` in an image
  whose base is pinned by digest. `import socket` and `import subprocess` raise ImportError naming the
  runner; `os.system` raises OSError naming it; `from realm import tools` still works, because the
  broker is the one door that stays open.
- **Read.** `test_broker_only_mode_removes_the_network_and_process_doors` reads
  `socket is blocked by the broker-only runner` and `os.system is blocked by the broker-only runner`
  off the worker's stderr; `test_broker_only_mode_reaches_the_broker_and_says_what_it_does_not_close`
  reads `tools 2` off its stdout and the mode's own lists from the result.
- **Refusal.** The image is built on demand if missing, and a failed build is a refusal naming the
  tail of the build error rather than a run that silently falls back to container mode.
- **Honest bound.** The guard is Python-level: a C extension that ignores `sys.meta_path`, or a
  syscall from an already-imported module, gets past it. `not_enforced` says exactly that, along with
  attestation, the shared kernel and the writable output mount.

---

## What is still open after these seven

- The broker-only mode closes the ordinary path (`import socket`, `os.system`), not every path. A
  worker that ships a C extension, or that calls a syscall from a module already imported, is bounded
  by the container rather than by the runner. Both facts are in `not_enforced` in those words.
- The container mode still pins its stock image by **tag** and says so. The broker-only mode pins its
  base by digest; its own derived image is a local tag, so a rebuild is a deliberate act on this host
  and nothing in the tree claims the derived image is reproducible elsewhere.
