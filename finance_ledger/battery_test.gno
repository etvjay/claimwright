package ledger

import (
	"fmt"
	"testing"

	"chain"
	"chain/runtime"

	evidence "gno.land/r/realm-ai-lab/evidence"
)

// The failure battery: six ways a financial system is asked to do something it must not do, each
// asserted on the message it refuses with. A battery that only counted failures would pass on a
// system that refuses everything; every case names the refusal it expects, so a refusal for the
// wrong reason fails the case.
//
// The battery is self-contained: it can run alone (`gno test -run TestFinanceBattery`) and it seeds
// what it needs. Two gno rules shape it. A crossing made inside a plain helper crosses from the
// helper's package realm, so every testing.SetRealm and every accepted call sits in the test's own
// frame; only the refused call is wrapped, and revive is what lets its abort be read.

const batteryTo = "battery-to"

func batteryStranger() address {
	return chain.PackageAddress("gno.land/r/realm-ai-lab/test/battery-stranger")
}
func batteryApprover() address {
	return chain.PackageAddress("gno.land/r/realm-ai-lab/test/battery-approver")
}

// attempt runs one refused call and returns the message the ledger aborted with, or "" if it did
// not refuse at all.
func attempt(fn func()) string {
	raised := revive(fn)
	if raised == nil {
		return ""
	}
	return fmt.Sprint(raised)
}

// refined counts a case only when the refusal is the one expected.
func refined(t *testing.T, name, got, want string, passed *int) {
	if got != want {
		t.Fatalf("battery case %q refused with %q, want %q", name, got, want)
	}
	*passed++
}

func TestFinanceBattery(cur realm, t *testing.T) {
	seedPayer()
	passed := 0
	total := 6

	// 1. double spend: the same posting key cannot leave the same account twice.
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	if _, ok := controller[batteryTo]; !ok {
		Open(cross(cur), batteryTo)
	}
	Transfer(cross(cur), payerAcct, batteryTo, 5, "battery-double-1", "first")
	refined(t, "double spend",
		attempt(func() { Transfer(cross(cur), payerAcct, batteryTo, 5, "battery-double-1", "second") }),
		"duplicate key", &passed)

	// 2. replay: an approved proposal settles once.
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	SetBudget(cross(cur), 1000)
	AddApprover(cross(cur), batteryApprover())
	replayID := Propose(cross(cur), batteryTo, 3, "battery-replay-1")
	testing.SetRealm(testing.NewUserRealm(batteryApprover()))
	Approve(cross(cur), replayID)
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	SettleProposal(cross(cur), replayID)
	refined(t, "replay",
		attempt(func() { SettleProposal(cross(cur), replayID) }),
		"proposal is already settled", &passed)

	// 3. late evidence: an escrow never releases on evidence that has not come back fulfilled.
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	if _, ok := controller["battery-payer"]; !ok {
		Open(cross(cur), "battery-payer")
		Deposit(cross(cur), "battery-payer", 100, "battery-seed-1", "seed")
	}
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	unfulfilled := evidence.Request(cross(cur), "battery-evidence-1", escrowSource,
		payerAddr().String(), 30)
	escrowID := CommitEscrow(cross(cur), "battery-payer", batteryTo, 20, unfulfilled,
		runtime.ChainHeight()+20)
	refined(t, "late evidence",
		attempt(func() { ReleaseEscrow(cross(cur), escrowID) }),
		"evidence is not fulfilled: pending", &passed)

	// 4. unauthorized approver: approval is a second address, not a second call.
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	approveID := Propose(cross(cur), batteryTo, 2, "battery-approver-1")
	testing.SetRealm(testing.NewUserRealm(batteryStranger()))
	refined(t, "unauthorized approver",
		attempt(func() { Approve(cross(cur), approveID) }),
		"caller is not an approver", &passed)

	// 5. operations while paused: the brake is checked by the entry points.
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	Pause(cross(cur))
	pausedMessage := attempt(func() {
		Deposit(cross(cur), payerAcct, 1, "battery-paused-1", "while paused")
	})
	Resume(cross(cur))
	refined(t, "operations while paused", pausedMessage, "ledger is paused", &passed)

	// 6. self-transfer: an account cannot pay itself, which would post two legs for no movement.
	refined(t, "self-transfer",
		attempt(func() { Transfer(cross(cur), payerAcct, payerAcct, 1, "battery-self-1", "self") }),
		"transfer to the same account", &passed)

	t.Logf("FINANCE %d/%d", passed, total)
	if passed != total {
		t.Fatalf("battery passed %d of %d", passed, total)
	}
}
