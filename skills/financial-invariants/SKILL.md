---
name: financial-invariants
description: The six failure cases a financial realm must refuse, as a runnable battery - double spend, replay, late evidence, unauthorized approver, operations while paused, and self-transfer - with the escrow and treasury rules they protect. Use when writing or reviewing a ledger, an escrow, a treasury, or any code that moves a balance, and before claiming a payment path is safe.
---

# financial-invariants

A payment path is not safe because it works when used correctly. It is safe when the
things a caller will try are refused with a reason. The six cases below are the ones
this lab's ledger answers for, and each one names the message it refuses with, so a
system that refuses for the wrong reason fails the case rather than passing it.

[`finance_ledger/battery_test.gno`](../../finance_ledger/battery_test.gno) is the
battery. [`escrow.gno`](../../finance_ledger/escrow.gno) and
[`treasury.gno`](../../finance_ledger/treasury.gno) are the rules it protects.

## Pinned reference

- `TestFinanceBattery` — six cases, one tally, run alone or with the package.
- Escrow states: `escrow-open` → `escrow-released`, `escrow-disputed` → `escrow-released`
  or `escrow-reclaimed`, `escrow-open` → `escrow-reclaimed`. No other transition exists.
- Treasury states: `proposed` → `approved` → `settled`, and `approved` → `revoked`.
  A revoked approval cannot settle.
- Criteria: the `finance` group in `eval/criteria.json` (L1, FA1–FA5, FB1–FB5) and
  `FINANCE_CRITERIA.md` §B–§C.

## The battery

```sh
sh examples/battery.sh
```

Observed (exit 0):

```text
FINANCE 6/6
```

| Case | The refusal |
|---|---|
| double spend | `duplicate key` — the same posting key cannot leave the same account twice |
| replay | `proposal is already settled` |
| late evidence | `evidence is not fulfilled: pending` — the escrow asks the evidence realm |
| unauthorized approver | `caller is not an approver` |
| operations while paused | `ledger is paused` |
| self-transfer | `transfer to the same account` |

## The rules behind the cases

- **Escrow releases only on evidence the realm itself reads.** `ReleaseEscrow` calls the
  evidence realm's `Status` for the job the escrow names; a string the caller supplies is
  not evidence.
- **A dispute is settled by one recorded address.** `NameReviewer` sets it once, the way
  `AuthorizePayer` does; a role the next transaction can reassign is a role anybody takes.
- **Expiry is a fact, not an authority.** Anyone may record a reclaim after the deadline,
  and the money returns to the payer regardless of who noticed.
- **Proposing moves nothing.** The budget is checked at proposal time, so an impossible
  proposal is refused before anybody is asked to approve it.
- **A revoked approval cannot settle**, and the refusal says `approval was revoked` rather
  than reporting a generic failure.

## What this does not prove

- **Not audited.** No independent security review has run against this ledger.
- **No custody.** A deposit records a claim, not a transfer: nothing here checks that the
  unit of money exists, and no real value is held.
- **One disk, one process.** The pause flag and the journals are local state; two
  deployments are two ledgers with the same code.
- **The battery is a floor, not a proof.** It covers the six cases named; it does not
  cover rounding, fee-on-transfer tokens, or cross-realm reentrancy, because none of them
  exist in this design — a claim that is worth checking again if any of them arrives.
