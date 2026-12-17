package ledger

import (
	"strconv"
	"strings"
	"testing"

	"chain"
)

// Realm state is global to the package and shared with ledger_test.gno, so every test here opens
// its own accounts and spends its own posting keys.
//
// Two gno details shape this file, both observed rather than assumed:
//
//   - testing.SetRealm and the crossing call must both sit in the test function's own frame. A
//     realm call made inside a plain helper crosses from the helper's package realm, so the
//     identity the test set is silently ignored - which is how a stranger's request first
//     appeared to succeed.
//   - account setup therefore writes the package's own tables instead of going through Open, and
//     the entry points under test are called from the test body. TestP1 goes through the real
//     Open/Deposit/AuthorizePayer path to prove that path works.

func payerAddr() address { return chain.PackageAddress("gno.land/r/realm-ai-lab/test/payer") }
func payeeAddr() address { return chain.PackageAddress("gno.land/r/realm-ai-lab/test/payee") }
func strangerAddr() address {
	return chain.PackageAddress("gno.land/r/realm-ai-lab/test/stranger")
}

// seedPayer leaves the package in the state AuthorizePayer would: one payer, funded account.
func seedPayer() {
	if payer.String() != "" {
		return
	}
	payer = payerAddr()
	payerAcct = "treasury"
	controller["treasury"] = payerAddr()
	balances["treasury"] = 1000
	order = append(order, "treasury")
	// The opening balance is written as a journal entry too: the ledger's invariant is that the
	// sum of balances equals the sum of the journal, and a seeded balance with no entry would
	// break it for every audit that runs after this helper.
	journal = append(journal, Entry{Seq: int64(len(journal)), Account: "treasury", Amount: 1000,
		Ref: "seed-treasury", Memo: "seed"})
	applied["seed-treasury"] = true
}

// seedAccount gives an account an owner without spending Open, so a test can settle to a payee it
// is not acting as. Open's own authority is covered by the ledger tests.
func seedAccount(name string, who address) {
	if _, ok := controller[name]; ok {
		return
	}
	controller[name] = who
	balances[name] = 0
	order = append(order, name)
}

func TestP1PayerIsAuthorizedOnce(cur realm, t *testing.T) {
	if existing, _ := AuthorizedPayer(); existing == "" {
		testing.SetRealm(testing.NewUserRealm(payerAddr()))
		Open(cross(cur), "treasury")
		Deposit(cross(cur), "treasury", 1000, "setup-treasury-1", "seed")
		AuthorizePayer(cross(cur), "treasury")
	}
	recorded, account := AuthorizedPayer()
	if account != "treasury" {
		t.Fatalf("payer account is %q, want treasury", account)
	}
	if recorded != payerAddr().String() {
		t.Fatalf("payer is %q, want the address that authorized %q", recorded, payerAddr().String())
	}
	testing.SetRealm(testing.NewUserRealm(strangerAddr()))
	expectPanic(t, "payer is already authorized", func() {
		AuthorizePayer(cross(cur), "stranger-account")
	})
	if again, _ := AuthorizedPayer(); again != recorded {
		t.Fatalf("a refused authorization changed the payer from %q to %q", recorded, again)
	}
}

func TestP2StrangerCannotRequestAPayout(cur realm, t *testing.T) {
	seedPayer()
	seedAccount("vendor-a", payeeAddr())
	testing.SetRealm(testing.NewUserRealm(strangerAddr()))
	expectPanic(t, "caller is not the authorized payer", func() {
		RequestPayout(cross(cur), payeeAddr(), "vendor-a", 50, "pay-stranger-1", 100)
	})
}

func TestP3RequestRecordsWhatWasPromised(cur realm, t *testing.T) {
	seedPayer()
	seedAccount("vendor-b", payeeAddr())
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	id := RequestPayout(cross(cur), payeeAddr(), "vendor-b", 75, "pay-record-1", 40)
	info := PayoutInfo(id)
	if info.Payee != payeeAddr() {
		t.Fatalf("payee recorded as %s, want %s", info.Payee, payeeAddr())
	}
	if info.Amount != 75 || info.PayeeAccount != "vendor-b" || info.DeadlineHeight != 40 {
		t.Fatalf("recorded %d to %s by %d, want 75 to vendor-b by 40",
			info.Amount, info.PayeeAccount, info.DeadlineHeight)
	}
	if state := PayoutState(id); state != "pending" {
		t.Fatalf("state is %q, want pending", state)
	}
}

func TestP4RepeatReturnsTheSameJobAndCreatesOne(cur realm, t *testing.T) {
	seedPayer()
	seedAccount("vendor-c", payeeAddr())
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	before := PayoutCount()
	first := RequestPayout(cross(cur), payeeAddr(), "vendor-c", 20, "pay-repeat-1", 50)
	second := RequestPayout(cross(cur), payeeAddr(), "vendor-c", 20, "pay-repeat-1", 50)
	if first != second {
		t.Fatalf("repeat made payment %d, want the first one %d", second, first)
	}
	if after := PayoutCount(); after != before+1 {
		t.Fatalf("count went from %d to %d, want one new payment", before, after)
	}
}

func TestP5ReusedKeyForADifferentAmountIsRefused(cur realm, t *testing.T) {
	seedPayer()
	seedAccount("vendor-d", payeeAddr())
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	RequestPayout(cross(cur), payeeAddr(), "vendor-d", 20, "pay-reuse-1", 50)
	expectPanic(t, "idempotency key reused for a different payout", func() {
		RequestPayout(cross(cur), payeeAddr(), "vendor-d", 25, "pay-reuse-1", 50)
	})
}

func TestP6BadAmountOrPayeeIsRefused(cur realm, t *testing.T) {
	seedPayer()
	seedAccount("vendor-e", payeeAddr())
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	expectPanic(t, "amount must be positive", func() {
		RequestPayout(cross(cur), payeeAddr(), "vendor-e", 0, "pay-bad-amount-1", 50)
	})
	var nobody address
	expectPanic(t, "payee must be named", func() {
		RequestPayout(cross(cur), nobody, "vendor-e", 10, "pay-bad-payee-1", 50)
	})
}

func TestP7OnlyThePayeeSettles(cur realm, t *testing.T) {
	seedPayer()
	seedAccount("vendor-f", payeeAddr())
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	id := RequestPayout(cross(cur), payeeAddr(), "vendor-f", 30, "pay-authority-1", 60)
	testing.SetRealm(testing.NewUserRealm(strangerAddr()))
	expectPanic(t, "caller is not the payee", func() {
		SettlePayout(cross(cur), id, 55)
	})
	if state := PayoutState(id); state != "pending" {
		t.Fatalf("state moved to %q on a refused settlement", state)
	}
}

func TestP8SettlementPostsOnePairAndPays(cur realm, t *testing.T) {
	seedPayer()
	seedAccount("vendor-g", payeeAddr())
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	id := RequestPayout(cross(cur), payeeAddr(), "vendor-g", 40, "pay-settle-1", 60)
	payerBefore, payeeBefore := Balance("treasury"), Balance("vendor-g")
	testing.SetRealm(testing.NewUserRealm(payeeAddr()))
	SettlePayout(cross(cur), id, 55)
	if state := PayoutState(id); state != Paid {
		t.Fatalf("state is %q, want paid", state)
	}
	if got := Balance("treasury"); got != payerBefore-40 {
		t.Fatalf("payer balance %d, want %d", got, payerBefore-40)
	}
	if got := Balance("vendor-g"); got != payeeBefore+40 {
		t.Fatalf("payee balance %d, want %d", got, payeeBefore+40)
	}
	if legs := PaymentLegs(id); len(legs) != 2 {
		t.Fatalf("payment has %d legs, want 2", len(legs))
	}
}

func TestP9DoubleSubmissionSettlesOnce(cur realm, t *testing.T) {
	seedPayer()
	seedAccount("vendor-h", payeeAddr())
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	id := RequestPayout(cross(cur), payeeAddr(), "vendor-h", 15, "pay-double-1", 90)
	testing.SetRealm(testing.NewUserRealm(payeeAddr()))
	before := Balance("vendor-h")
	SettlePayout(cross(cur), id, 80)
	expectPanic(t, "payment is not pending", func() {
		SettlePayout(cross(cur), id, 81)
	})
	if got := Balance("vendor-h"); got != before+15 {
		t.Fatalf("payee moved %d, want 15 - a second submission paid twice", got-before)
	}
	if legs := PaymentLegs(id); len(legs) != 2 {
		t.Fatalf("journal holds %d legs for one payment, want 2", len(legs))
	}
}

func TestP10LatePaymentIsExpiredNotPaid(cur realm, t *testing.T) {
	seedPayer()
	seedAccount("vendor-i", payeeAddr())
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	id := RequestPayout(cross(cur), payeeAddr(), "vendor-i", 10, "pay-late-1", 20)
	before := Balance("vendor-i")
	testing.SetRealm(testing.NewUserRealm(payeeAddr()))
	expectPanic(t, "deadline passed", func() {
		SettlePayout(cross(cur), id, 21)
	})
	if state := PayoutState(id); state != "pending" {
		t.Fatalf("state is %q after a late attempt, want pending", state)
	}
	testing.SetRealm(testing.NewUserRealm(strangerAddr()))
	ExpirePayout(cross(cur), id, 22)
	if state := PayoutState(id); state != "expired" {
		t.Fatalf("state is %q, want expired", state)
	}
	testing.SetRealm(testing.NewUserRealm(payeeAddr()))
	expectPanic(t, "payment is not pending", func() {
		SettlePayout(cross(cur), id, 23)
	})
	if legs := PaymentLegs(id); len(legs) != 0 {
		t.Fatalf("an expired payment has %d legs, want none", len(legs))
	}
	if got := Balance("vendor-i"); got != before {
		t.Fatalf("payee balance moved to %d on an expired payment, want %d", got, before)
	}
}

func TestP11InsufficientBalanceIsRefused(cur realm, t *testing.T) {
	seedPayer()
	seedAccount("vendor-j", payeeAddr())
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	id := RequestPayout(cross(cur), payeeAddr(), "vendor-j", 100000, "pay-poor-1", 60)
	testing.SetRealm(testing.NewUserRealm(payeeAddr()))
	expectPanic(t, "insufficient balance", func() {
		SettlePayout(cross(cur), id, 50)
	})
	if state := PayoutState(id); state != "pending" {
		t.Fatalf("state is %q after a refused settlement, want pending", state)
	}
}

func TestP12UnknownPayeeAccountIsRefused(cur realm, t *testing.T) {
	seedPayer()
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	id := RequestPayout(cross(cur), payeeAddr(), "ghost-account", 5, "pay-ghost-1", 60)
	testing.SetRealm(testing.NewUserRealm(payeeAddr()))
	expectPanic(t, "unknown payee account", func() {
		SettlePayout(cross(cur), id, 50)
	})
}

// reconcileCounts reads the reconciliation line. The figure is ledger-wide, and realm state is
// shared by every test in the package, so a test asserts the change it caused rather than a number
// that depends on which tests ran before it.
func reconcileCounts(line string) map[string]int {
	counts := map[string]int{}
	for _, field := range strings.Split(line, " ") {
		parts := strings.Split(field, "=")
		if len(parts) != 2 {
			continue
		}
		if value, err := strconv.Atoi(parts[1]); err == nil {
			counts[parts[0]] = value
		}
	}
	return counts
}

func TestP13ReconciliationCountsEachSettlementOnce(cur realm, t *testing.T) {
	seedPayer()
	seedAccount("vendor-k", payeeAddr())
	before := reconcileCounts(ReconcilePayments())
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	a := RequestPayout(cross(cur), payeeAddr(), "vendor-k", 5, "pay-rec-a", 60)
	b := RequestPayout(cross(cur), payeeAddr(), "vendor-k", 7, "pay-rec-b", 60)
	RequestPayout(cross(cur), payeeAddr(), "vendor-k", 9, "pay-rec-c", 60)
	testing.SetRealm(testing.NewUserRealm(payeeAddr()))
	SettlePayout(cross(cur), a, 50)
	SettlePayout(cross(cur), b, 51)
	line := ReconcilePayments()
	after := reconcileCounts(line)
	t.Logf("reconcile %s", line)
	if after["unpaired"] != 0 {
		t.Fatalf("reconciliation reports %d unpaired payments in %q", after["unpaired"], line)
	}
	if after["payments"]-before["payments"] != 3 {
		t.Fatalf("payments rose by %d, want 3 (%q)", after["payments"]-before["payments"], line)
	}
	if after["paid"]-before["paid"] != 2 {
		t.Fatalf("paid rose by %d, want 2 (%q)", after["paid"]-before["paid"], line)
	}
	if after["legs"]-before["legs"] != 4 {
		t.Fatalf("legs rose by %d, want 4 - one pair per settled payment (%q)",
			after["legs"]-before["legs"], line)
	}
}

func TestP14LegsCarryThePaymentKeyAndBalance(cur realm, t *testing.T) {
	seedPayer()
	seedAccount("vendor-l", payeeAddr())
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	id := RequestPayout(cross(cur), payeeAddr(), "vendor-l", 12, "pay-legs-1", 60)
	testing.SetRealm(testing.NewUserRealm(payeeAddr()))
	SettlePayout(cross(cur), id, 55)
	legs := PaymentLegs(id)
	if len(legs) != 2 {
		t.Fatalf("got %d legs, want 2", len(legs))
	}
	if legs[0].Ref != "pay-legs-1" || legs[1].Ref != "pay-legs-1" {
		t.Fatalf("legs carry %q and %q, want the payment key", legs[0].Ref, legs[1].Ref)
	}
	var sum int64
	for i := 0; i < len(legs); i++ {
		sum += legs[i].Amount
	}
	if sum != 0 {
		t.Fatalf("legs sum to %d, want 0 - the pair must balance", sum)
	}
}

func TestP15OnlyThePayerCancelsAPromise(cur realm, t *testing.T) {
	seedPayer()
	seedAccount("vendor-m", payeeAddr())
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	id := RequestPayout(cross(cur), payeeAddr(), "vendor-m", 11, "pay-cancel-1", 60)
	testing.SetRealm(testing.NewUserRealm(payeeAddr()))
	expectPanic(t, "unauthorized requester", func() {
		CancelPayout(cross(cur), id)
	})
	testing.SetRealm(testing.NewUserRealm(payerAddr()))
	CancelPayout(cross(cur), id)
	if state := PayoutState(id); state != "canceled" {
		t.Fatalf("state is %q, want canceled", state)
	}
}
