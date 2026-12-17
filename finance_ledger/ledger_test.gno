package ledger

import (
	"fmt"
	"strings"
	"testing"

	"chain"
)

// Realm state is global to the package and survives from one test to the next, so every test
// uses its own accounts and posting keys. Sharing them would make the second test inherit the
// first test's balances and duplicate-key table, and the failure would look like a ledger bug.

func alice() address { return chain.PackageAddress("gno.land/r/realm-ai-lab/test/alice") }
func bob() address   { return chain.PackageAddress("gno.land/r/realm-ai-lab/test/bob") }

func expectPanic(t *testing.T, want string, fn func()) {
	// A panic raised across a realm boundary cannot be observed with recover, so the abort is
	// captured with revive, the way upstream uassert does it.
	raised := revive(fn)
	if raised == nil {
		t.Fatal("expected abort: " + want)
	}
	if message := fmt.Sprint(raised); message != want {
		t.Fatal("wrong abort, wanted " + want + ", got " + message)
	}
}

func TestBalancesEqualTheJournalAfterEveryPosting(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(alice()))
	// Supply and the audit walk are ledger-wide, and realm state is shared by every test in the
	// package, so this test asserts what its own three postings did rather than a total that
	// depends on which tests ran first.
	supplyBefore := Supply()
	entriesBefore := int64(len(journal))
	Open(cross(cur), "t1-cash")
	Deposit(cross(cur), "t1-cash", 100, "t1-dep-1", "opening")
	Open(cross(cur), "t1-payable")
	Withdraw(cross(cur), "t1-cash", 25, "t1-wd-1", "to bank")
	Transfer(cross(cur), "t1-cash", "t1-payable", 30, "t1-tr-1", "accrual")

	if got := Balance("t1-cash"); got != 45 {
		t.Fatalf("cash balance: want 45, got %d", got)
	}
	if got := Balance("t1-payable"); got != 30 {
		t.Fatalf("payable balance: want 30, got %d", got)
	}
	if got := Supply() - supplyBefore; got != 75 {
		t.Fatalf("supply moved by %d, want 75 (100 in, 25 out)", got)
	}
	if got := SumBalances(); got != Supply() {
		t.Fatalf("sum of balances %d disagrees with supply %d", got, Supply())
	}
	if walked := Audit() - entriesBefore; walked != 4 {
		t.Fatalf("audit walked %d new entries, want 4", walked)
	}
}

func TestDuplicateKeyIsRefused(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(alice()))
	Open(cross(cur), "t2-cash")
	Deposit(cross(cur), "t2-cash", 10, "t2-retry", "first")
	before := int64(len(journal))
	expectPanic(t, "duplicate key", func() {
		Deposit(cross(cur), "t2-cash", 10, "t2-retry", "second")
	})
	if got := int64(len(journal)); got != before {
		t.Fatalf("journal grew to %d after a refused retry, want %d", got, before)
	}
	if got := Balance("t2-cash"); got != 10 {
		t.Fatalf("balance after a refused retry: want 10, got %d", got)
	}
}

func TestTransferRefusesInsufficientBalance(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(alice()))
	Open(cross(cur), "t3-cash")
	Deposit(cross(cur), "t3-cash", 10, "t3-dep-1", "opening")
	Open(cross(cur), "t3-payable")
	before := int64(len(journal))
	expectPanic(t, "insufficient balance", func() {
		Transfer(cross(cur), "t3-cash", "t3-payable", 11, "t3-tr-1", "too much")
	})
	if Balance("t3-cash") != 10 || Balance("t3-payable") != 0 {
		t.Fatalf("refused transfer moved money: cash %d, payable %d",
			Balance("t3-cash"), Balance("t3-payable"))
	}
	if got := int64(len(journal)); got != before {
		t.Fatalf("journal grew to %d after a refused transfer, want %d", got, before)
	}
}

func TestWithdrawCannotGoNegative(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(alice()))
	Open(cross(cur), "t4-cash")
	Deposit(cross(cur), "t4-cash", 4, "t4-dep-1", "opening")
	expectPanic(t, "insufficient balance", func() {
		Withdraw(cross(cur), "t4-cash", 5, "t4-wd-1", "overdraw")
	})
	if got := Balance("t4-cash"); got != 4 {
		t.Fatalf("balance after a refused withdrawal: want 4, got %d", got)
	}
}

func TestOnlyTheControllerCanMoveAnAccount(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(alice()))
	Open(cross(cur), "t5-cash")
	Deposit(cross(cur), "t5-cash", 10, "t5-dep-1", "opening")

	testing.SetRealm(testing.NewUserRealm(bob()))
	expectPanic(t, "caller does not control the account", func() {
		Deposit(cross(cur), "t5-cash", 5, "t5-dep-2", "not mine")
	})
	expectPanic(t, "account is controlled by another address", func() {
		Open(cross(cur), "t5-cash")
	})
	expectPanic(t, "unknown account", func() {
		Deposit(cross(cur), "t5-savings", 5, "t5-dep-3", "never opened")
	})
	if got := Balance("t5-cash"); got != 10 {
		t.Fatalf("a stranger changed the balance: want 10, got %d", got)
	}
}

func TestRenderShowsTotalsAndOneAccountsJournal(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(alice()))
	Open(cross(cur), "t6-cash")
	Deposit(cross(cur), "t6-cash", 100, "t6-dep-1", "opening")
	Withdraw(cross(cur), "t6-cash", 25, "t6-wd-1", "to bank")

	detail := Render("t6-cash")
	// The journal is package state, so this test's sequence numbers depend on what ran before it:
	// assert the rows by content, not by position.
	for _, want := range []string{"balance=75", "| 100 | t6-dep-1 | opening |",
		"| -25 | t6-wd-1 | to bank |"} {
		if !strings.Contains(detail, want) {
			t.Fatalf("account view is missing " + want + ":\n" + detail)
		}
	}
	summary := Render("")
	for _, want := range []string{"t6-cash balance=75", "sum_of_balances=", "supply="} {
		if !strings.Contains(summary, want) {
			t.Fatalf("summary is missing " + want + ":\n" + summary)
		}
	}
	if got := Render("t6-nothing"); !strings.Contains(got, "account not found: t6-nothing") {
		t.Fatalf("unknown account read: " + got)
	}
}

func TestMemoCannotForgeARow(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(alice()))
	Open(cross(cur), "t7-cash")
	expectPanic(t, "memo not allowed", func() {
		Deposit(cross(cur), "t7-cash", 1, "t7-dep-1", "ok | 0 | 1000 | forged |")
	})
	expectPanic(t, "memo not allowed", func() {
		Deposit(cross(cur), "t7-cash", 1, "t7-dep-2", "line\nbreak")
	})
	if got := Balance("t7-cash"); got != 0 {
		t.Fatalf("a refused memo still posted: balance %d", got)
	}
}
