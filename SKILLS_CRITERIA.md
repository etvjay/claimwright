# Skills criteria

Written 2026-12-17, before the skills.

Scope: PRODUCT.md's Layer 4 names twelve skills in four groups. Four exist
(`agent-capsules`, `agent-permissions`, `keeper-scheduling`, `pod-operations`). The other eight
are the last devtools gap, and this document fixes what "exists" means for them before any is
written, because a skill that documents something that is not there is the most expensive kind of
documentation: it reads as capability.

## S. Every skill

- **S1.** The skill lives at `skills/<name>/SKILL.md` with frontmatter naming the skill and a
  description that says when to use it, in the form the four shipped skills use.
- **S2.** It carries a **pinned reference**: the file or files it documents, with their anchors and
  the criteria clause they implement. If the reference does not exist, the skill is not written —
  it waits for the feature rather than describing an intention.
- **S3.** It ships at least one **working example** that exits 0 and at least one **failing
  example** that exits 1, each a script under `examples/`. An example runs from the repository
  root, uses no network and no paid call, and needs no key beyond the isolated test keybase a
  gate provides.
- **S4.** The observed output is quoted in the skill, and the quote is checked: every non-empty
  quoted line must appear in the run's actual output, so a claim about a read cannot drift from
  the read.
- **S5.** Each skill states what it does **not** prove. A skill that only says what works is a
  brochure.
- **S6.** Every command a skill tells a reader to run exists; `eval/skills_check.py` (TK5) holds
  this for all skills, including these.

## R. Readiness

Three of the eight document code that exists. Three need a feature built first. Two are partly
there. A skill is written only when its reference is real, so this table is the plan:

| Skill | Reference today | Status |
| --- | --- | --- |
| `realm-eval` | `realm/evalharness.py`, `EVAL_CRITERIA.md`, `bin/realm eval` | written |
| `realm-jobs` | `realm/templates/agreement/agreement.gno` and its tests, `gno_tests.py` | written |
| `realm-composition` | `phase0_crossing/`, `COMPOSE_CRITERIA.md` | blocked on a failing case: its working example runs today (`PACKAGES 5/5` including `phase0_crossing`), but the honest failing case is a realm calling a user-only entry point, which needs a two-package fixture `gno test` cannot assemble (COMPOSE C1) |
| `typed-decisions` | the in-VM classifier and its golden vectors, `typed_*` contract | ready to write |
| `attested-http` | `evidence_worker.py` source allowlist, `EVIDENCE_CRITERIA.md` | ready to write; its examples need a disposable chain, so it waits for a gate that provides one |
| `json-projection` | `realm/projection.py`, `PROJECTION_CRITERIA.md`, `bin/realm project` | written (the selector was built first, then documented) |
| `long-running-jobs` | **none**: submit/poll is described, not implemented | blocked on the feature |
| `financial-invariants` | partial: the ledger primitives exist, the invariant suite does not | blocked on the suite |

## G. Gate

- **G1.** `eval/skills.sh` runs every skill's examples, prints one line per example with its exit
  code, and fails if a working example exits non-zero, a failing example exits zero, or an example
  prints nothing.
- **G2.** The same gate checks S4 for every skill it runs: each non-empty line of the skill's
  quoted block appears in the output the gate just observed.
- **G3.** The gate prints `SKILLS <n>/<n>` over the skills that ship both an example and a
  failing example, and exits non-zero if any of them fails its own read.
