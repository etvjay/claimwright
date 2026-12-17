package ledger

import (
	"strings"
	"testing"

	"chain"
	"chain/runtime"

	evidence "gno.land/r/realm-ai-lab/evidence"
)

// Escrow asks the evidence realm a question, so these tests need real evidence jobs - pending,
// fulfilled, and one waiting to expire. They are created through the evidence realm's own entry
// points, which is the only way a job can exist.

const (
	escrowSource  = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_day.geojson"
	escrowAnswer  = "7b226465636973696f6e223a2022726576696577222c2022726561736f6e223a20225553475320746573742e227d"
	escrowStamp   = "1797276480000"
	escrowPayee   = "vendor-e1"
	escrowPayerAc = "escrow-payer"
)

func escrowPayer() address { return chain.PackageAddress("gno.land/r/realm-ai-lab/test/escrow-user") }
func escrowWorker() address {
	return chain.PackageAddress("gno.land/r/realm-ai-lab/test/escrow-worker")
}
func escrowJudge() address {
	return chain.PackageAddress("gno.land/r/realm-ai-lab/test/escrow-reviewer")
}

func TestE1CommitMovesMoneyIntoTheEscrow(cur realm, t *testing.T) {
	// Every crossing has to sit in the test's own frame: a call made inside a helper crosses from
	// the helper's package realm, so the identity the test set would be ignored. Seeding therefore
	// happens here rather than in a shared helper, and it goes through Deposit so the journal keeps
	// balancing.
	testing.SetRealm(testing.NewUserRealm(escrowPayer()))
	if _, ok := controller[escrowPayerAc]; !ok {
		Open(cross(cur), escrowPayerAc)
		Deposit(cross(cur), escrowPayerAc, 500, "escrow-seed-1", "seed")
		controller[escrowPayee] = escrowWorker()
		balances[escrowPayee] = 0
		order = append(order, escrowPayee)
	}
	job := 1 // any id will do: every refusal below is decided before the evidence is read
	before := Balance(escrowPayerAc)
	testing.SetRealm(testing.NewUserRealm(escrowPayer()))
	id := CommitEscrow(cross(cur), escrowPayerAc, escrowPayee, 100, job, runtime.ChainHeight()+20)
	if got := Balance(escrowPayerAc); got != before-100 {
		t.Fatalf("payer balance %d, want %d", got, before-100)
	}
	if got := Balance(escrowAccount(id)); got != 100 {
		t.Fatalf("escrow holds %d, want 100", got)
	}
	if state := EscrowState(id); state != EscrowOpen {
		t.Fatalf("state is %q, want %q", state, EscrowOpen)
	}
	if got := Balance(escrowPayee); got != 0 {
		t.Fatalf("payee was paid %d before any release", got)
	}
}

func TestE2ReleaseRefusesWhileTheEvidenceIsPending(cur realm, t *testing.T) {
	// Every crossing has to sit in the test's own frame: a call made inside a helper crosses from
	// the helper's package realm, so the identity the test set would be ignored. Seeding therefore
	// happens here rather than in a shared helper, and it goes through Deposit so the journal keeps
	// balancing.
	testing.SetRealm(testing.NewUserRealm(escrowPayer()))
	if _, ok := controller[escrowPayerAc]; !ok {
		Open(cross(cur), escrowPayerAc)
		Deposit(cross(cur), escrowPayerAc, 500, "escrow-seed-1", "seed")
		controller[escrowPayee] = escrowWorker()
		balances[escrowPayee] = 0
		order = append(order, escrowPayee)
	}
	testing.SetRealm(testing.NewUserRealm(escrowPayer()))
	job := evidence.Request(cross(cur), "escrow-e2", escrowSource, escrowWorker().String(), 30)
	testing.SetRealm(testing.NewUserRealm(escrowPayer()))
	id := CommitEscrow(cross(cur), escrowPayerAc, escrowPayee, 50, job, runtime.ChainHeight()+20)
	expectPanic(t, "evidence is not fulfilled: pending", func() {
		ReleaseEscrow(cross(cur), id)
	})
	if state := EscrowState(id); state != EscrowOpen {
		t.Fatalf("state moved to %q on a refused release", state)
	}
}

func TestE3ReleaseOnFulfilledEvidencePaysOnce(cur realm, t *testing.T) {
	// Every crossing has to sit in the test's own frame: a call made inside a helper crosses from
	// the helper's package realm, so the identity the test set would be ignored. Seeding therefore
	// happens here rather than in a shared helper, and it goes through Deposit so the journal keeps
	// balancing.
	testing.SetRealm(testing.NewUserRealm(escrowPayer()))
	if _, ok := controller[escrowPayerAc]; !ok {
		Open(cross(cur), escrowPayerAc)
		Deposit(cross(cur), escrowPayerAc, 500, "escrow-seed-1", "seed")
		controller[escrowPayee] = escrowWorker()
		balances[escrowPayee] = 0
		order = append(order, escrowPayee)
	}
	testing.SetRealm(testing.NewUserRealm(escrowPayer()))
	job := evidence.Request(cross(cur), "escrow-e3", escrowSource, escrowWorker().String(), 30)
	testing.SetRealm(testing.NewUserRealm(escrowWorker()))
	evidence.Fulfill(cross(cur), job, strings.Repeat("a", 64), escrowStamp,
		strings.Repeat("b", 64), "fixture", "review", "review", 1, escrowAnswer)
	before := Balance(escrowPayee)
	testing.SetRealm(testing.NewUserRealm(escrowPayer()))
	id := CommitEscrow(cross(cur), escrowPayerAc, escrowPayee, 75, job, runtime.ChainHeight()+20)
	ReleaseEscrow(cross(cur), id)
	if got := Balance(escrowPayee); got != before+75 {
		t.Fatalf("payee moved to %d, want %d", got, before+75)
	}
	if got := Balance(escrowAccount(id)); got != 0 {
		t.Fatalf("escrow still holds %d after release", got)
	}
	expectPanic(t, "escrow is already released", func() {
		ReleaseEscrow(cross(cur), id)
	})
}

func TestE4StrangerCannotDispute(cur realm, t *testing.T) {
	// Every crossing has to sit in the test's own frame: a call made inside a helper crosses from
	// the helper's package realm, so the identity the test set would be ignored. Seeding therefore
	// happens here rather than in a shared helper, and it goes through Deposit so the journal keeps
	// balancing.
	testing.SetRealm(testing.NewUserRealm(escrowPayer()))
	if _, ok := controller[escrowPayerAc]; !ok {
		Open(cross(cur), escrowPayerAc)
		Deposit(cross(cur), escrowPayerAc, 500, "escrow-seed-1", "seed")
		controller[escrowPayee] = escrowWorker()
		balances[escrowPayee] = 0
		order = append(order, escrowPayee)
	}
	job := 1 // any id will do: every refusal below is decided before the evidence is read
	testing.SetRealm(testing.NewUserRealm(escrowPayer()))
	id := CommitEscrow(cross(cur), escrowPayerAc, escrowPayee, 40, job, runtime.ChainHeight()+20)
	testing.SetRealm(testing.NewUserRealm(escrowJudge()))
	expectPanic(t, "caller is not a party to the escrow", func() {
		DisputeEscrow(cross(cur), id, "the evidence is thin")
	})
}

func TestE5OnlyTheRecordedReviewerSettlesADispute(cur realm, t *testing.T) {
	// Every crossing has to sit in the test's own frame: a call made inside a helper crosses from
	// the helper's package realm, so the identity the test set would be ignored. Seeding therefore
	// happens here rather than in a shared helper, and it goes through Deposit so the journal keeps
	// balancing.
	testing.SetRealm(testing.NewUserRealm(escrowPayer()))
	if _, ok := controller[escrowPayerAc]; !ok {
		Open(cross(cur), escrowPayerAc)
		Deposit(cross(cur), escrowPayerAc, 500, "escrow-seed-1", "seed")
		controller[escrowPayee] = escrowWorker()
		balances[escrowPayee] = 0
		order = append(order, escrowPayee)
	}
	if Reviewer() == "" {
		testing.SetRealm(testing.NewUserRealm(escrowPayer()))
		NameReviewer(cross(cur), escrowJudge())
	}
	job := 1 // any id will do: every refusal below is decided before the evidence is read
	testing.SetRealm(testing.NewUserRealm(escrowPayer()))
	id := CommitEscrow(cross(cur), escrowPayerAc, escrowPayee, 60, job, runtime.ChainHeight()+20)
	DisputeEscrow(cross(cur), id, "the citation does not match the claim")
	if state := EscrowState(id); state != EscrowDisputed {
		t.Fatalf("state is %q, want %q", state, EscrowDisputed)
	}
	before := Balance(escrowPayee)
	testing.SetRealm(testing.NewUserRealm(escrowPayer()))
	expectPanic(t, "caller is not the recorded reviewer", func() {
		SettleDispute(cross(cur), id, true)
	})
	testing.SetRealm(testing.NewUserRealm(escrowJudge()))
	SettleDispute(cross(cur), id, true)
	if got := Balance(escrowPayee); got != before+60 {
		t.Fatalf("payee moved to %d, want %d", got, before+60)
	}
	if state := EscrowState(id); state != EscrowReleased {
		t.Fatalf("state is %q, want %q", state, EscrowReleased)
	}
}

func TestE6ReclaimNeedsTheDeadlineAndReturnsToThePayer(cur realm, t *testing.T) {
	// Every crossing has to sit in the test's own frame: a call made inside a helper crosses from
	// the helper's package realm, so the identity the test set would be ignored. Seeding therefore
	// happens here rather than in a shared helper, and it goes through Deposit so the journal keeps
	// balancing.
	testing.SetRealm(testing.NewUserRealm(escrowPayer()))
	if _, ok := controller[escrowPayerAc]; !ok {
		Open(cross(cur), escrowPayerAc)
		Deposit(cross(cur), escrowPayerAc, 500, "escrow-seed-1", "seed")
		controller[escrowPayee] = escrowWorker()
		balances[escrowPayee] = 0
		order = append(order, escrowPayee)
	}
	job := 1 // any id will do: every refusal below is decided before the evidence is read
	deadline := runtime.ChainHeight() + 20
	testing.SetRealm(testing.NewUserRealm(escrowPayer()))
	id := CommitEscrow(cross(cur), escrowPayerAc, escrowPayee, 30, job, deadline)
	expectPanic(t, "escrow has not timed out", func() {
		ReclaimEscrow(cross(cur), id, deadline)
	})
	before := Balance(escrowPayerAc)
	ReclaimEscrow(cross(cur), id, deadline+1)
	if got := Balance(escrowPayerAc); got != before+30 {
		t.Fatalf("payer moved to %d, want %d", got, before+30)
	}
	if state := EscrowState(id); state != EscrowReclaimed {
		t.Fatalf("state is %q, want %q", state, EscrowReclaimed)
	}
	expectPanic(t, "escrow was reclaimed", func() {
		ReleaseEscrow(cross(cur), id)
	})
}

func TestE7CommitRefusesWhatItCannotHold(cur realm, t *testing.T) {
	// Every crossing has to sit in the test's own frame: a call made inside a helper crosses from
	// the helper's package realm, so the identity the test set would be ignored. Seeding therefore
	// happens here rather than in a shared helper, and it goes through Deposit so the journal keeps
	// balancing.
	testing.SetRealm(testing.NewUserRealm(escrowPayer()))
	if _, ok := controller[escrowPayerAc]; !ok {
		Open(cross(cur), escrowPayerAc)
		Deposit(cross(cur), escrowPayerAc, 500, "escrow-seed-1", "seed")
		controller[escrowPayee] = escrowWorker()
		balances[escrowPayee] = 0
		order = append(order, escrowPayee)
	}
	job := 1 // any id will do: every refusal below is decided before the evidence is read
	testing.SetRealm(testing.NewUserRealm(escrowPayer()))
	expectPanic(t, "escrow to the same account", func() {
		CommitEscrow(cross(cur), escrowPayerAc, escrowPayerAc, 10, job, runtime.ChainHeight()+20)
	})
	expectPanic(t, "unknown payee account", func() {
		CommitEscrow(cross(cur), escrowPayerAc, "nobody-home", 10, job, runtime.ChainHeight()+20)
	})
	expectPanic(t, "amount must be positive", func() {
		CommitEscrow(cross(cur), escrowPayerAc, escrowPayee, 0, job, runtime.ChainHeight()+20)
	})
	expectPanic(t, "insufficient balance", func() {
		CommitEscrow(cross(cur), escrowPayerAc, escrowPayee, 100000, job, runtime.ChainHeight()+20)
	})
}
