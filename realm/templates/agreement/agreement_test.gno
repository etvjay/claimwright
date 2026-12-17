package __PKGNAME__

import (
	"fmt"
	"strconv"
	"strings"
	"testing"

	"chain"
)

func testAddress(name string) address {
	return chain.PackageAddress("gno.land/r/__NAME__/test/" + name)
}

func expectPanic(t *testing.T, want string, fn func()) {
	// recover() cannot observe a panic raised in another realm, so the abort is
	// captured with revive, the way upstream uassert does it.
	raised := revive(fn)
	if raised == nil {
		t.Fatal("expected abort: " + want)
	}
	if message := fmt.Sprint(raised); message != want {
		t.Fatal("wrong abort, wanted " + want + ", got " + message)
	}
}

func TestLifecycle(cur realm, t *testing.T) {
	requester := testAddress("requester")
	fulfiller := testAddress("fulfiller")
	outsider := testAddress("outsider")

	testing.SetHeight(100)
	testing.SetRealm(testing.NewUserRealm(requester))
	if id := Request(cross(cur), "window-1", fulfiller.String(), 30); id != 1 {
		t.Fatalf("expected request 1, got " + fmt.Sprint(id))
	}
	if !strings.Contains(Render("1"), "state=pending") {
		t.Fatal("a fresh request should be pending")
	}

	testing.SetRealm(testing.NewUserRealm(outsider))
	expectPanic(t, "unauthorized fulfiller", func() {
		Fulfill(cross(cur), 1, 50, "reported by the wrong key")
	})

	testing.SetRealm(testing.NewUserRealm(fulfiller))
	Fulfill(cross(cur), 1, __ACCEPT_OBSERVED__, "within the limit")
	if got := Render("1"); !strings.Contains(got, "state=accepted") || !strings.Contains(got, "accepted=1") {
		t.Fatal("an in-limit report should be accepted: " + got)
	}
	expectPanic(t, "request is not pending", func() {
		Fulfill(cross(cur), 1, 10, "second report")
	})

	testing.SetRealm(testing.NewUserRealm(requester))
	Request(cross(cur), "window-2", fulfiller.String(), 10)
	testing.SetRealm(testing.NewUserRealm(fulfiller))
	Fulfill(cross(cur), 2, __REJECT_OBSERVED__, "over the limit")
	if got := Render("2"); !strings.Contains(got, "state=rejected") || !strings.Contains(got, "accepted=1") {
		t.Fatal("an over-limit report should be rejected without incrementing accepted: " + got)
	}

	// The deadline is checked against chain height, so a height past it refuses work.
	Request(cross(cur), "window-3", fulfiller.String(), 2)
	testing.SkipHeights(10)
	expectPanic(t, "deadline passed", func() {
		Fulfill(cross(cur), 3, 1, "too late")
	})

	testing.SetRealm(testing.NewUserRealm(requester))
	testing.SetRealm(testing.NewUserRealm(testAddress("reader")))
	if got := Status(cross(cur), 1); !strings.HasPrefix(got, "accepted __ACCEPT_OBSERVED__") {
		t.Fatal("Status should report the accepted job, got: " + got)
	}

	testing.SetRealm(testing.NewUserRealm(requester))
	expectPanic(t, "window already requested", func() {
		Request(cross(cur), "window-1", fulfiller.String(), 10)
	})
	expectPanic(t, "unknown request id", func() {
		Fulfill(cross(cur), 99, 1, "nobody asked for this")
	})
}

// Status is the crossing read another realm uses; it reports the same fact Render
// shows. It is checked here rather than in a test of its own because test
// functions in one package share state and run in order, so a second test reading
// job 1 would silently depend on this one having run first.

// The libraries are used, not merely imported: these two tests exercise the reads that exist only
// because the pattern delegates to the shared packages.
func TestLibraryReads(cur realm, t *testing.T) {
	requester := testAddress("requester")
	fulfiller := testAddress("fulfiller")

	testing.SetHeight(200)
	testing.SetRealm(testing.NewUserRealm(requester))
	id := Request(cross(cur), "window-libs", fulfiller.String(), 20)

	testing.SetRealm(testing.NewUserRealm(fulfiller))
	if got := Waited(cross(cur), id, 10); got != "missed 1 window since height 200" {
		t.Fatal("the block it was opened in is one window, got " + got)
	}
	testing.SetHeight(215)
	if got := Waited(cross(cur), id, 10); got != "missed 2 windows since height 200" {
		t.Fatal("fifteen blocks is two windows of ten, got " + got)
	}
	testing.SetHeight(200)
	Fulfill(cross(cur), id, limit-1, "answered")
	if got := PayloadState(cross(cur), id); got != "unbound" {
		t.Fatal("a decision with no digest is unbound, got " + got)
	}
	digest := "sha256:592fa44c4f6d514be714daba8e3c9eb7c141b5d3b46f7a33f04163211478103c"
	BindPayload(cross(cur), id, digest)
	if got := PayloadState(cross(cur), id); got != "bound" {
		t.Fatal("after binding the payload is bound, got " + got)
	}
	if got := CheckPayload(cross(cur), id, digest); got != "bound" {
		t.Fatal("the bound digest should check, got " + got)
	}
	other := "sha256:403fdcfff903be73fbfe124d876f634d51c8a6d0ce4834b552f677170f526616"
	expectPanic(t, "claim was bound to "+digest+", not "+other, func() {
		CheckPayload(cross(cur), id, other)
	})
}

func TestLibraryRefusals(cur realm, t *testing.T) {
	requester := testAddress("requester")
	fulfiller := testAddress("fulfiller")
	outsider := testAddress("outsider")

	testing.SetHeight(300)
	testing.SetRealm(testing.NewUserRealm(requester))
	id := Request(cross(cur), "window-libs-2", fulfiller.String(), 20)

	testing.SetRealm(testing.NewUserRealm(fulfiller))
	expectPanic(t, "there is no decision to bind a payload to", func() {
		BindPayload(cross(cur), id, "sha256:592fa44c4f6d514be714daba8e3c9eb7c141b5d3b46f7a33f04163211478103c")
	})
	Fulfill(cross(cur), id, limit-1, "answered")
	// An outsider cannot attach a digest to somebody else's answer.
	testing.SetRealm(testing.NewUserRealm(outsider))
	expectPanic(t, "unauthorized fulfiller", func() {
		BindPayload(cross(cur), id, "sha256:592fa44c4f6d514be714daba8e3c9eb7c141b5d3b46f7a33f04163211478103c")
	})
	// A decision claim cannot be bound with a malformed digest: the library refuses the shape.
	testing.SetRealm(testing.NewUserRealm(fulfiller))
	expectPanic(t, "a digest is sha256: followed by 64 hex characters, not 592fa44c", func() {
		BindPayload(cross(cur), id, "592fa44c")
	})
}

// acceptedNow reads the standing-acceptance counter off the page. The counter is global to the
// package, so every test below compares it before and after rather than asserting a number that a
// previous test happened to leave behind.
func acceptedNow(t *testing.T) int {
	page := Render("")
	mark := "\naccepted="
	at := strings.Index(page, mark)
	if at < 0 {
		t.Fatal("no accepted counter in render: " + page)
	}
	rest := page[at+len(mark):]
	end := strings.Index(rest, "\n")
	if end < 0 {
		end = len(rest)
	}
	value, err := strconv.Atoi(rest[:end])
	if err != nil {
		t.Fatal("the accepted counter is not a number: " + rest[:end])
	}
	return value
}

func TestDelegationReportsWithoutDeciding(cur realm, t *testing.T) {
	requester := testAddress("requester")
	fulfiller := testAddress("fulfiller")
	delegate := testAddress("delegate")

	testing.SetHeight(400)
	testing.SetRealm(testing.NewUserRealm(requester))
	id := Request(cross(cur), "window-delegated", fulfiller.String(), 50)

	testing.SetRealm(testing.NewUserRealm(fulfiller))
	Delegate(cross(cur), id, delegate.String(), 20, requester.String(), 1)
	if got := GrantState(cross(cur), id); got != "active" {
		t.Fatal("a fresh delegation is active, got " + got)
	}
	if got := ReportState(cross(cur), id); got != "pending 0/1" {
		t.Fatal("the counter starts at zero of one, got " + got)
	}
	before := acceptedNow(t)

	testing.SetRealm(testing.NewUserRealm(delegate))
	Fulfill(cross(cur), id, limit-1, "reported by the delegate")
	if got := Render(strconv.Itoa(id)); !strings.Contains(got, "state=reported") {
		t.Fatal("a delegated report does not decide: " + got)
	}
	if parsed := acceptedNow(t); parsed != before {
		t.Fatal("a report waiting for consent must not move the accepted counter")
	}
	if got := Status(cross(cur), id); !strings.HasPrefix(got, "reported ") {
		t.Fatal("Status should read the report, got " + got)
	}
	expectPanic(t, "request is not pending", func() {
		Fulfill(cross(cur), id, limit-1, "second report")
	})

	testing.SetRealm(testing.NewUserRealm(requester))
	ApproveReport(cross(cur), id)
	if got := Render(strconv.Itoa(id)); !strings.Contains(got, "state=accepted") {
		t.Fatal("the threshold was met, so the decision lands: " + got)
	}
	if parsed := acceptedNow(t); parsed != before+1 {
		t.Fatal("an accepted decision counts once")
	}
	if got := ReportState(cross(cur), id); got != "executed 1/1" {
		t.Fatal("the proposal executed, got " + got)
	}
	expectPanic(t, "proposal was already executed", func() {
		WithdrawApproval(cross(cur), id)
	})
}

func TestDelegationRefusals(cur realm, t *testing.T) {
	requester := testAddress("requester")
	fulfiller := testAddress("fulfiller")
	outsider := testAddress("outsider")
	delegate := testAddress("delegate")
	elsewhere := testAddress("elsewhere")

	testing.SetHeight(500)
	testing.SetRealm(testing.NewUserRealm(requester))
	id := Request(cross(cur), "window-delegation-refusals", fulfiller.String(), 100)

	testing.SetRealm(testing.NewUserRealm(outsider))
	expectPanic(t, "only the named fulfiller may delegate", func() {
		Delegate(cross(cur), id, outsider.String(), 10, requester.String(), 1)
	})

	testing.SetRealm(testing.NewUserRealm(fulfiller))
	expectPanic(t, "invalid delegate address", func() {
		Delegate(cross(cur), id, "not-an-address", 10, requester.String(), 1)
	})
	expectPanic(t, "invalid delegation expiry", func() {
		Delegate(cross(cur), id, delegate.String(), 0, requester.String(), 1)
	})
	expectPanic(t, "a party cannot be the other party's delegate", func() {
		Delegate(cross(cur), id, requester.String(), 10, requester.String(), 1)
	})
	expectPanic(t, "a delegated report needs at least one countersigner", func() {
		Delegate(cross(cur), id, delegate.String(), 10, " , ", 1)
	})
	expectPanic(t, "invalid countersigner address: g1nobody", func() {
		Delegate(cross(cur), id, delegate.String(), 10, "g1nobody", 1)
	})
	expectPanic(t, "a threshold below one approval is not a threshold", func() {
		Delegate(cross(cur), id, delegate.String(), 10, requester.String(), 0)
	})
	expectPanic(t, "a threshold of 2 approvals cannot be met by 1 approvers", func() {
		Delegate(cross(cur), id, delegate.String(), 10, requester.String(), 2)
	})
	expectPanic(t, "the approver set names the same address twice", func() {
		Delegate(cross(cur), id, delegate.String(), 10, requester.String()+","+requester.String(), 1)
	})

	Delegate(cross(cur), id, delegate.String(), 10, requester.String(), 1)
	expectPanic(t, "delegation already granted to "+delegate.String(), func() {
		Delegate(cross(cur), id, delegate.String(), 10, requester.String(), 1)
	})
	expectPanic(t, "job is already delegated", func() {
		Delegate(cross(cur), id, elsewhere.String(), 10, requester.String(), 1)
	})

	testing.SetRealm(testing.NewUserRealm(requester))
	expectPanic(t, "only the granter may revoke a delegation", func() {
		RevokeDelegation(cross(cur), id)
	})
	testing.SetRealm(testing.NewUserRealm(fulfiller))
	RevokeDelegation(cross(cur), id)
	if got := GrantState(cross(cur), id); got != "revoked" {
		t.Fatal("a revoked grant reads revoked, got " + got)
	}
	expectPanic(t, "grant was already revoked at height 500", func() {
		RevokeDelegation(cross(cur), id)
	})

	testing.SetRealm(testing.NewUserRealm(delegate))
	expectPanic(t, "grant was revoked at height 500", func() {
		Fulfill(cross(cur), id, limit-1, "after revocation")
	})

	// An expired grant is refused with the height it expired at, on a job of its own so the
	// revocation above cannot be what refused it.
	testing.SetHeight(600)
	testing.SetRealm(testing.NewUserRealm(requester))
	expiring := Request(cross(cur), "window-expiring", fulfiller.String(), 50)
	testing.SetRealm(testing.NewUserRealm(fulfiller))
	Delegate(cross(cur), expiring, delegate.String(), 2, requester.String(), 1)
	testing.SkipHeights(3)
	testing.SetRealm(testing.NewUserRealm(delegate))
	expectPanic(t, "grant expired at height 602", func() {
		Fulfill(cross(cur), expiring, limit-1, "too late")
	})
}

func TestApprovalsThresholdAndWithdrawal(cur realm, t *testing.T) {
	requester := testAddress("requester")
	fulfiller := testAddress("fulfiller")
	delegate := testAddress("delegate")
	first := testAddress("countersigner-one")
	second := testAddress("countersigner-two")
	outsider := testAddress("outsider")

	testing.SetHeight(700)
	testing.SetRealm(testing.NewUserRealm(requester))
	id := Request(cross(cur), "window-approvals", fulfiller.String(), 50)
	testing.SetRealm(testing.NewUserRealm(fulfiller))
	Delegate(cross(cur), id, delegate.String(), 20, first.String()+","+second.String(), 2)

	testing.SetRealm(testing.NewUserRealm(delegate))
	Fulfill(cross(cur), id, limit-1, "reported by the delegate")
	// A report that decided on its own would make the approval calls below panic out of the test
	// rather than fail it, and a panic hides the refusal the suite exists to print.
	if got := Render(strconv.Itoa(id)); !strings.Contains(got, "state=reported") {
		t.Fatal("the delegate's report should be waiting for consent: " + got)
	}

	testing.SetRealm(testing.NewUserRealm(first))
	ApproveReport(cross(cur), id)
	if got := ReportState(cross(cur), id); got != "pending 1/2" {
		t.Fatal("one of two is still pending, got " + got)
	}
	if got := Render(strconv.Itoa(id)); !strings.Contains(got, "state=reported") {
		t.Fatal("below the threshold the job is still reported: " + got)
	}
	expectPanic(t, "caller already approved", func() {
		ApproveReport(cross(cur), id)
	})

	testing.SetRealm(testing.NewUserRealm(outsider))
	expectPanic(t, "caller is not an approver", func() {
		ApproveReport(cross(cur), id)
	})

	testing.SetRealm(testing.NewUserRealm(first))
	WithdrawApproval(cross(cur), id)
	if got := ReportState(cross(cur), id); got != "pending 0/2" {
		t.Fatal("a withdrawn approval is not counted, got " + got)
	}
	ApproveReport(cross(cur), id)
	testing.SetRealm(testing.NewUserRealm(second))
	ApproveReport(cross(cur), id)
	if got := ReportState(cross(cur), id); got != "executed 2/2" {
		t.Fatal("the second approval lands the decision, got " + got)
	}
	if got := Status(cross(cur), id); !strings.HasPrefix(got, "accepted ") {
		t.Fatal("the delegate's in-limit report is accepted, got " + got)
	}
}

func TestDisputeRestoresOrOverturns(cur realm, t *testing.T) {
	requester := testAddress("requester")
	fulfiller := testAddress("fulfiller")
	outsider := testAddress("outsider")
	judge := testAddress("judge")
	digest := "sha256:592fa44c4f6d514be714daba8e3c9eb7c141b5d3b46f7a33f04163211478103c"

	testing.SetHeight(800)
	testing.SetRealm(testing.NewUserRealm(requester))
	dismissed := Request(cross(cur), "window-dismissed", fulfiller.String(), 50)
	testing.SetRealm(testing.NewUserRealm(fulfiller))
	Fulfill(cross(cur), dismissed, limit-1, "answered")
	before := acceptedNow(t)

	testing.SetRealm(testing.NewUserRealm(outsider))
	expectPanic(t, "only a party to the job may contest it", func() {
		Contest(cross(cur), dismissed, judge.String(), digest, 10)
	})

	testing.SetRealm(testing.NewUserRealm(requester))
	expectPanic(t, "there is no decision to contest", func() {
		pending := Request(cross(cur), "window-uncontested", fulfiller.String(), 10)
		Contest(cross(cur), pending, judge.String(), digest, 10)
	})

	Contest(cross(cur), dismissed, judge.String(), digest, 10)
	if got := Render(strconv.Itoa(dismissed)); !strings.Contains(got, "state=contested") ||
		!strings.Contains(got, "stands=accepted") || !strings.Contains(got, "contest=open") {
		t.Fatal("a contest holds the decision it is reviewing: " + got)
	}
	if parsed := acceptedNow(t); parsed != before-1 {
		t.Fatal("a contested acceptance is not a standing acceptance")
	}
	expectPanic(t, "the job was already contested", func() {
		Contest(cross(cur), dismissed, judge.String(), digest, 10)
	})

	testing.SetRealm(testing.NewUserRealm(outsider))
	expectPanic(t, "caller is not the adjudicator", func() {
		Resolve(cross(cur), dismissed, "dismissed")
	})
	testing.SetRealm(testing.NewUserRealm(judge))
	expectPanic(t, "an outcome is upheld or dismissed, not maybe", func() {
		Resolve(cross(cur), dismissed, "maybe")
	})
	Resolve(cross(cur), dismissed, "dismissed")
	if got := Render(strconv.Itoa(dismissed)); !strings.Contains(got, "state=accepted") ||
		!strings.Contains(got, "contest=resolved dismissed") {
		t.Fatal("a dismissed contest restores the decision: " + got)
	}
	if parsed := acceptedNow(t); parsed != before {
		t.Fatal("a restored acceptance counts again")
	}

	// A window that closed refuses the contest rather than accepting it late.
	testing.SetHeight(900)
	testing.SetRealm(testing.NewUserRealm(requester))
	late := Request(cross(cur), "window-late-contest", fulfiller.String(), 50)
	testing.SetRealm(testing.NewUserRealm(fulfiller))
	Fulfill(cross(cur), late, limit-1, "answered")
	testing.SkipHeights(5)
	testing.SetRealm(testing.NewUserRealm(requester))
	expectPanic(t, "the contest window closed at height 901", func() {
		Contest(cross(cur), late, judge.String(), digest, 1)
	})

	// Upheld: the decision does not stand, and the acceptance it removed stays removed.
	testing.SetHeight(950)
	testing.SetRealm(testing.NewUserRealm(requester))
	overturned := Request(cross(cur), "window-overturned", fulfiller.String(), 50)
	testing.SetRealm(testing.NewUserRealm(fulfiller))
	Fulfill(cross(cur), overturned, limit-1, "answered")
	standing := acceptedNow(t)
	testing.SetRealm(testing.NewUserRealm(requester))
	Contest(cross(cur), overturned, judge.String(), digest, 10)
	testing.SetRealm(testing.NewUserRealm(judge))
	Resolve(cross(cur), overturned, "upheld")
	if got := Render(strconv.Itoa(overturned)); !strings.Contains(got, "state=overturned") {
		t.Fatal("an upheld contest overturns the decision: " + got)
	}
	if parsed := acceptedNow(t); parsed != standing-1 {
		t.Fatal("an overturned acceptance is not counted")
	}
}

func TestDisputeTimeoutIsUndecided(cur realm, t *testing.T) {
	requester := testAddress("requester")
	fulfiller := testAddress("fulfiller")
	outsider := testAddress("outsider")
	judge := testAddress("judge")
	digest := "sha256:403fdcfff903be73fbfe124d876f634d51c8a6d0ce4834b552f677170f526616"

	testing.SetHeight(1100)
	testing.SetRealm(testing.NewUserRealm(requester))
	id := Request(cross(cur), "window-timeout", fulfiller.String(), 50)
	testing.SetRealm(testing.NewUserRealm(fulfiller))
	Fulfill(cross(cur), id, limit-1, "answered")
	before := acceptedNow(t)

	testing.SetRealm(testing.NewUserRealm(requester))
	Contest(cross(cur), id, judge.String(), digest, 10)
	testing.SetRealm(testing.NewUserRealm(outsider))
	expectPanic(t, "the deadline has not passed: height 1100 is not after 1110", func() {
		CloseUndecided(cross(cur), id)
	})

	testing.SkipHeights(11)
	testing.SetRealm(testing.NewUserRealm(judge))
	expectPanic(t, "adjudicator is out of time: deadline passed at height 1110", func() {
		Resolve(cross(cur), id, "dismissed")
	})
	testing.SetRealm(testing.NewUserRealm(outsider))
	CloseUndecided(cross(cur), id)
	if got := Render(strconv.Itoa(id)); !strings.Contains(got, "state=undecided") ||
		!strings.Contains(got, "contest=undecided undecided") {
		t.Fatal("a timeout is its own outcome: " + got)
	}
	if parsed := acceptedNow(t); parsed != before-1 {
		t.Fatal("an undecided contest does not restore the acceptance")
	}
	expectPanic(t, "dispute is already resolved", func() {
		Resolve(cross(cur), id, "dismissed")
	})
}
