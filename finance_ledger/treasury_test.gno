package ledger

import (
	"testing"

	"chain"
)

// Treasury state is package state, so each test uses its own destination account and its own
// posting keys, and seeds what it needs inline: a crossing made inside a helper crosses from the
// helper's package realm, which would silently ignore the identity the test set.

const treasuryDest = "vendor-t1"

func treasuryApprover() address {
	return chain.PackageAddress("gno.land/r/realm-ai-lab/test/treasury-approver")
}
func treasuryStranger() address {
	return chain.PackageAddress("gno.land/r/realm-ai-lab/test/treasury-stranger")
}

func TestT1BudgetRefusesBeforeApprovalIsSought(cur realm, t *testing.T) {
	seedPayer()
	if _, ok := controller[treasuryDest]; !ok {
		controller[treasuryDest] = treasuryStranger()
		balances[treasuryDest] = 0
		order = append(order, treasuryDest)
	}
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	SetBudget(cross(cur), 200)
	before := Balance(payerAcct)
	expectPanic(t, "over budget", func() {
		Propose(cross(cur), treasuryDest, 300, "treasury-over-1")
	})
	id := Propose(cross(cur), treasuryDest, 50, "treasury-ok-1")
	if got := Balance(payerAcct); got != before {
		t.Fatalf("proposing moved the payer balance from %d to %d", before, got)
	}
	if state := ProposalState(id); state != ProposalProposed {
		t.Fatalf("state is %q, want %q", state, ProposalProposed)
	}
}

func TestT2OnlyAnApproverApproves(cur realm, t *testing.T) {
	seedPayer()
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	SetBudget(cross(cur), 1000)
	AddApprover(cross(cur), treasuryApprover())
	id := Propose(cross(cur), treasuryDest, 20, "treasury-approve-refused-1")
	testing.SetRealm(testing.NewUserRealm(treasuryStranger()))
	expectPanic(t, "caller is not an approver", func() {
		Approve(cross(cur), id)
	})
	if state := ProposalState(id); state != ProposalProposed {
		t.Fatalf("state moved to %q on a refused approval", state)
	}
}

func TestT3ApprovedProposalSettlesOnce(cur realm, t *testing.T) {
	seedPayer()
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	SetBudget(cross(cur), 1000)
	AddApprover(cross(cur), treasuryApprover())
	id := Propose(cross(cur), treasuryDest, 15, "treasury-settle-1")
	testing.SetRealm(testing.NewUserRealm(treasuryApprover()))
	Approve(cross(cur), id)
	before := Balance(treasuryDest)
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	SettleProposal(cross(cur), id)
	if got := Balance(treasuryDest); got != before+15 {
		t.Fatalf("destination moved to %d, want %d", got, before+15)
	}
	if state := ProposalState(id); state != ProposalSettled {
		t.Fatalf("state is %q, want %q", state, ProposalSettled)
	}
	expectPanic(t, "proposal is already settled", func() {
		SettleProposal(cross(cur), id)
	})
}

func TestT4RevokedApprovalCannotSettle(cur realm, t *testing.T) {
	seedPayer()
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	SetBudget(cross(cur), 1000)
	AddApprover(cross(cur), treasuryApprover())
	id := Propose(cross(cur), treasuryDest, 25, "treasury-revoke-1")
	testing.SetRealm(testing.NewUserRealm(treasuryApprover()))
	Approve(cross(cur), id)
	RevokeApproval(cross(cur), id)
	before := Balance(treasuryDest)
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	expectPanic(t, "approval was revoked", func() {
		SettleProposal(cross(cur), id)
	})
	if got := Balance(treasuryDest); got != before {
		t.Fatalf("destination moved to %d after a revoked approval, want %d", got, before)
	}
	if state := ProposalState(id); state != ProposalRevoked {
		t.Fatalf("state is %q, want %q", state, ProposalRevoked)
	}
}

func TestT5ASettlementNeedsAnApprovalFirst(cur realm, t *testing.T) {
	seedPayer()
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	SetBudget(cross(cur), 1000)
	id := Propose(cross(cur), treasuryDest, 5, "treasury-unapproved-1")
	expectPanic(t, "proposal is not approved", func() {
		SettleProposal(cross(cur), id)
	})
}

func TestT6ProposeRefusesWhatItCannotMean(cur realm, t *testing.T) {
	seedPayer()
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	SetBudget(cross(cur), 1000)
	expectPanic(t, "transfer to the same account", func() {
		Propose(cross(cur), payerAcct, 5, "treasury-self-1")
	})
	Propose(cross(cur), treasuryDest, 5, "treasury-dup-1")
	expectPanic(t, "duplicate proposal key", func() {
		Propose(cross(cur), treasuryDest, 6, "treasury-dup-1")
	})
	expectPanic(t, "unknown destination account", func() {
		Propose(cross(cur), "nowhere", 5, "treasury-unknown-1")
	})
}

func TestT7PauseStopsWritesAndSaysSo(cur realm, t *testing.T) {
	seedPayer()
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	Pause(cross(cur))
	if !Paused() {
		t.Fatal("the ledger did not pause")
	}
	expectPanic(t, "ledger is paused", func() {
		Deposit(cross(cur), payerAcct, 1, "treasury-paused-deposit-1", "while paused")
	})
	expectPanic(t, "ledger is paused", func() {
		Transfer(cross(cur), payerAcct, treasuryDest, 1, "treasury-paused-transfer-1", "while paused")
	})
	Resume(cross(cur))
	Deposit(cross(cur), payerAcct, 1, "treasury-resumed-deposit-1", "after resume")
	expectPanic(t, "ledger is not paused", func() {
		Resume(cross(cur))
	})
}

func TestT8TreasuryControlsBelongToThePayer(cur realm, t *testing.T) {
	seedPayer()
	testing.SetRealm(testing.NewUserRealm(treasuryStranger()))
	expectPanic(t, "caller is not the authorized payer", func() {
		SetBudget(cross(cur), 10)
	})
	expectPanic(t, "caller is not the authorized payer", func() {
		Pause(cross(cur))
	})
}
