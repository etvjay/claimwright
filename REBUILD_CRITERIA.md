# Rebuild criteria

These are the clauses the `rebuild` group grades. They have been stated in
`eval/criteria.json` since the group was added; this document records them as they
stand so that an amendment to one of them has a home with a date on it, which is what
CL9 asks for. Each line quotes the statement and the threshold the run applies.

## RB1 — The pinned toolchain is verified by checksum before use, at a named release and source commit

- **Observe:** setup.py --check output and the verification code.
- **Threshold:** every binary reports ok, the version is v1.8.1 and the source is at the pinned commit.
- **Check:** `./read.sh setup-check "# exit: 0" "gno-src at 296f29ac3a70" "gno version: v1.8.1" && ./code.sh ../setup.py "checksum mismatch"`.

## RB2 — A single command runs every gate and prints one line per gate

- **Observe:** the verify.py gate list and its collected output.
- **Threshold:** six named gates and GATES 6/6.
- **Check:** `./code.sh ../verify.py "GATES = [" && ./read.sh gates "GATES 6/6"`.

## RB3 — A clean clone of this commit provisions the toolchain and reaches GATES 6/6, and the same gate runs on a clean container with an empty home

- **Observe:** the rebuild read collected from a fresh clone in a temporary directory, and the
  archived container read (`eval/reads/container-gate.txt`) checked against the toolkit in this tree.
- **Threshold:** the clone's verify.py prints GATES 6/6, and the container archive exits 0, names a
  commit in this repository, carries two projects at GATES 4/4 with one accepted fulfillment and one
  rejection naming `unauthorized fulfiller`, and no toolkit file changed since that commit.
- **Check:** `./read.sh rebuild-gates "# exit: 0" "GATES 6/6" && ./read.sh container-check "# exit: 0" "container gate current"`.

## RB4 — A cold provision downloads the pinned bytes and verifies them before executing anything

- **Observe:** the rebuild-setup read from the clean clone.
- **Threshold:** setup.py exits 0 in the clone and the code hashes each partial download before installing it.
- **Check:** `./read.sh rebuild-setup "# exit: 0" && ./code.sh ../setup.py "sha256(partial)" "checksum mismatch"`.

## RB5 — No credential-shaped literal is in the tracked tree

- **Observe:** git grep over the tracked files for key and private-key shapes.
- **Threshold:** zero tracked files match.
- **Check:** `./secrets.sh`.

## RB6 — The score names the bytes it graded and the name still resolves

- **Observe:** the artefact record and a recomputed digest of the git tree.
- **Threshold:** the recomputed product tree digest of HEAD equals the digest the report records.
  The commit is printed for orientation and is not required to be HEAD.
- **Check:** `./artefact.sh`.
- **Amendment, 2026-12-16:** the threshold used to require "the recorded commit is HEAD". That
  cannot hold by construction once the report is committed, since the record commit moves HEAD
  after the run — the check never enforced it, so the prose was a promise the harness did not keep.
  The digest is the name that resolves; the commit is now printed as orientation only.

## RB7 — A toolchain checkout interrupted before its first commit is recoverable, not fatal

- **Observe:** the recovery tests in the unit run and the shipped helper.
- **Threshold:** both setup tests appear, the suite exits 0, and source_head returns None instead of raising.
- **Check:** `./read.sh unit "# exit: 0" "test_no_repository_is_none" "test_a_repository_without_head_is_none_not_an_exception" && ./code.sh ../setup.py "return None"`.

## Amendments

Amended 2026-12-16 (second): RB3 now also cites a container read. The old clause was satisfied by a
clean clone on this host, which still shares the kernel, the host toolchain, and the page cache a
previous download warmed; Phase 2's wording says "clean machine or container", and the record had
no run off this host. `eval/container/reproduce.sh` runs the same `realm init` / `realm test` gate
inside `debian:bookworm-slim` with an empty `HOME`, and `eval/container/check.sh` refuses the
archive once `realm/`, `bin/`, or `setup.py` moves, so the point cannot be inherited. Docker is
needed only to refresh the read; the scored check is offline, so a host without a container runtime
still grades.

Amended 2026-12-16: RB5's pattern now requires a private-key header to stand on its own line or carry a key body (`-----BEGIN[A-Z ]*PRIVATE KEY-----($|[A-Za-z0-9+/]{20,})`), because the previous pattern matched any mention of the header. Adding `realm/envelope.py` — which refuses private key material, and so necessarily names the shape in quotes — failed the repository against its own detector. The refinement is not a weakening: a planted PEM key still fails the scan, and `test_the_credential_scan_still_catches_a_planted_key` plants one in a scratch repository on every run to prove it, while `test_a_mention_of_the_shape_is_not_a_key` holds the other side of the line.

