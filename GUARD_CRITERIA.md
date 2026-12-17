# Guard criteria — what one graded change does to the grade

Written before the code that measures it, 2026-12-17. The clause below is a claim the README makes
about the harness itself, and a claim about the harness is the one claim a reader cannot check by
reading the product: nothing in the realm, the worker or the toolkit shows what happens to a grade
when the artefact moves. So it is measured, printed, and compared with what the README says.

- **G1.** One appended line in a graded file stales every criterion that resolves a collected read,
  and none when no graded file changes.

  - *observe:* two grades of one clone at the same commit. The clone is graded once with the reads
    collected for that commit; one line is appended to a graded file and committed; it is graded
    again. Both totals, both counts, and the two tree digests are printed, and the stale criterion
    set is compared with the criteria whose checks resolve a read.
  - *threshold:* every read-dependent criterion fails after the move (the count of stale verdicts
    equals the count of read-dependent criteria), the score falls below 25, and the README quotes
    the measured numbers exactly — the read-dependent count, the criterion total, and the score
    after the move. A README that quotes an older measurement fails this clause rather than passing
    quietly.
  - *fails closed:* a clone whose reads are missing or stale before the run is not a measurement of
    the guard, so the run refuses rather than reporting a baseline it cannot attribute.

The consequence for this repository: the numbers in the README's third paragraph are not prose, they
are a measurement with a date and a read behind them. When the rubric grows, the sentence moves with
it or the clause fails.
