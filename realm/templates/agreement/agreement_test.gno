package __PKGNAME__

import (
	"fmt"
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
