# JSON projection criteria

Written 2026-12-17, before the code.

Scope: PRODUCT.md Layer 1 asks for "a bounded, deterministic JSON selector inspired by Ritual JQ
where independent recomputation from submitted bytes matters. Missing, null, invalid, and
oversized inputs have explicit outcomes. Do not equate reproducible projection with source
authenticity." Nothing implements it, which is why `json-projection` is blocked in
`SKILLS_CRITERIA.md`. This writes the selector so the skill has a reference.

The selector exists so a third party holding the same bytes gets the same answer. That makes
three properties non-negotiable: it is a **function** of the bytes (no clock, no network, no
environment), it is **bounded** (no input can make it work unboundedly), and every failure is a
**named outcome** rather than an exception or a default.

## P. The selector

- **P1.** `realm project <file> --path <path>` prints the selected value as canonical JSON and
  the sha256 of the input bytes, so a reader can recompute the same answer from the same file.
  The same bytes and path always produce the same bytes of output.
- **P2.** The path language is small and closed: `$` is the document root, `.name` selects an
  object member, `[n]` selects an array element by non-negative index. Anything else — wildcards,
  slices, filters, functions, negative indices, expressions — is `invalid_path`, refused by name
  rather than interpreted generously. A generous selector is one nobody can reimplement.
- **P3.** Every outcome is explicit and distinguishable: `found`, `missing` (a member or index
  that is not there), `null` (the value is JSON null), `invalid_path`, `invalid_json`,
  `oversized` (input beyond the byte limit), `too_deep` (path or document beyond the segment or
  nesting limit). Exit 0 only for `found`; 1 for `missing` and `null`; 2 for the rest.
- **P4.** `null` is not "missing" and neither is "found with a null value": a realm that treats a
  null observation as absent will accept a report nobody made. The three outcomes are separate
  in the output, the exit code and the record.
- **P5.** The result record carries the input digest, the path, the outcome, and — for a found
  value — the value's canonical bytes and their digest. A worker's output digest can therefore be
  compared with an independent recomputation from the same source bytes.

## L. Limits

- **L1.** Bounded by construction: documents over 64 KiB are `oversized` without being parsed;
  nesting deeper than 32 is `too_deep`; a path with more than 16 segments is `too_deep`; an array
  index beyond the array length is `missing`, not an error.
- **L2.** The selector is pure: no file beyond the one named, no network, no environment read, no
  clock. Two runs on the same bytes in different directories produce identical output, which the
  tests check by running the same file twice from different working directories.
- **L3.** PROJECTION.md's warning is carried in the command's own output and docs: a reproducible
  projection proves what the bytes say, not that the bytes are true. Nothing here verifies a
  source, a signature or a claim.

## G. Gate

- **G1.** `eval/toolkit.sh project` exercises found, missing, null, invalid path, invalid JSON and
  oversized, prints `PROJECTION 6/6`, and each case carries its digest.
- **G2.** The same file projected twice from different working directories produces identical
  bytes, and the unit tests cover the three-way distinction in P4 plus every bound in L1.
