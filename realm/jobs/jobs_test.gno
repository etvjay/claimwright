package jobs

import (
	"fmt"
	"testing"

	"chain"
)

func alice() address { return chain.PackageAddress("gno.land/r/realm-ai-lab/test/job-alice") }
func bob() address   { return chain.PackageAddress("gno.land/r/realm-ai-lab/test/job-bob") }
func carol() address { return chain.PackageAddress("gno.land/r/realm-ai-lab/test/job-carol") }

// expectPanic asserts the refusal message exactly. A refusal that changes its wording is a
// behaviour change, and a caller that matches on the message should find out here.
func expectRefusal(t *testing.T, want string, fn func()) {
	t.Helper()
	var raised any
	func() {
		defer func() { raised = recover() }()
		fn()
	}()
	if raised == nil {
		t.Fatalf("expected refusal: %s", want)
	}
	if message := fmt.Sprint(raised); message != want {
		t.Fatalf("wrong refusal: want %q, got %q", want, message)
	}
}

func TestJ1RequestRecordsRequesterAndReturnsNewID(t *testing.T) {
	var r Registry
	id := r.Request(alice(), "user", "k1", bob(), 100)
	if id != 1 {
		t.Fatalf("first id: want 1, got %d", id)
	}
	got := r.Get(id)
	if got.Requester != alice() {
		t.Fatalf("requester not recorded")
	}
	if got.State != Pending {
		t.Fatalf("state: want pending, got %s", got.State)
	}
	if id2 := r.Request(carol(), "user", "k2", bob(), 100); id2 != 2 {
		t.Fatalf("second id: want 2, got %d", id2)
	}
}

func TestJ2UnknownDeadlineIsRefused(t *testing.T) {
	var r Registry
	expectRefusal(t, "deadline must be in the future", func() { r.Request(alice(), "user", "k1", bob(), 0) })
	if r.Count() != 0 {
		t.Fatalf("a refused request created %d jobs", r.Count())
	}
}

func TestJ3RequesterKindIsRecordedNotInferred(t *testing.T) {
	var r Registry
	userID := r.Request(alice(), "user", "k1", bob(), 100)
	realmID := r.Request(carol(), "realm", "k2", bob(), 100)
	if r.Get(userID).RequesterKind != "user" {
		t.Fatalf("user kind lost")
	}
	if r.Get(realmID).RequesterKind != "realm" {
		t.Fatalf("realm kind lost")
	}
}

func TestJ4IdempotencyKeyIsScopedToTheRequester(t *testing.T) {
	var r Registry
	first := r.Request(alice(), "user", "retry-me", bob(), 100)
	again := r.Request(alice(), "user", "retry-me", bob(), 100)
	if again != first {
		t.Fatalf("retry created a second job: %d then %d", first, again)
	}
	if r.Count() != 1 {
		t.Fatalf("count: want 1, got %d", r.Count())
	}
	other := r.Request(carol(), "user", "retry-me", bob(), 100)
	if other == first {
		t.Fatalf("the same key from another requester was treated as a retry")
	}
	if !r.KeyReused(alice(), "user", "retry-me", carol(), 100) {
		t.Fatalf("reuse with a different fulfiller not reported")
	}
	if r.KeyReused(alice(), "user", "retry-me", bob(), 100) {
		t.Fatalf("an exact retry was reported as reuse")
	}
	expectRefusal(t, "invalid idempotency key", func() { r.Request(alice(), "user", "bad key!", bob(), 100) })
}

func TestJ5ARequestWithNoFulfillerIsRefused(t *testing.T) {
	var r Registry
	var nobody address
	expectRefusal(t, "fulfiller must be named", func() { r.Request(alice(), "user", "k1", nobody, 100) })
	if r.Count() != 0 {
		t.Fatalf("a job that cannot complete was created")
	}
}

func TestJ6OnlyTheNamedFulfillerMayFulfil(t *testing.T) {
	var r Registry
	id := r.Request(alice(), "user", "k1", bob(), 100)
	expectRefusal(t, "unauthorized fulfiller", func() { r.Fulfill(id, carol(), "digest", 10, Accepted) })
	if r.Get(id).State != Pending {
		t.Fatalf("state moved on a refusal")
	}
}

func TestJ7AJobIsFulfilledOnce(t *testing.T) {
	var r Registry
	id := r.Request(alice(), "user", "k1", bob(), 100)
	r.Fulfill(id, bob(), "first-digest", 10, Accepted)
	expectRefusal(t, "job is not pending", func() { r.Fulfill(id, bob(), "second-digest", 10, Accepted) })
	if got := r.Get(id).PayloadDigest; got != "first-digest" {
		t.Fatalf("second fulfil overwrote the payload: %s", got)
	}
}

func TestJ8AFulfilAfterTheDeadlineIsRefused(t *testing.T) {
	var r Registry
	id := r.Request(alice(), "user", "k1", bob(), 100)
	expectRefusal(t, "deadline passed", func() { r.Fulfill(id, bob(), "digest", 101, Accepted) })
	if r.Get(id).State != Pending {
		t.Fatalf("a late fulfil moved the job")
	}
}

func TestJ9AFulfilOfATerminalJobNamesItsState(t *testing.T) {
	var r Registry
	accepted := r.Request(alice(), "user", "k1", bob(), 100)
	r.Fulfill(accepted, bob(), "digest", 10, Accepted)
	canceled := r.Request(alice(), "user", "k2", bob(), 100)
	r.Cancel(canceled, alice())
	expired := r.Request(alice(), "user", "k3", bob(), 100)
	r.Expire(expired, 200)

	expectRefusal(t, "job is not pending", func() { r.Fulfill(accepted, bob(), "d2", 20, Accepted) })
	expectRefusal(t, "job is not pending", func() { r.Fulfill(canceled, bob(), "d2", 20, Accepted) })
	expectRefusal(t, "job is not pending", func() { r.Fulfill(expired, bob(), "d2", 201, Accepted) })
}

func TestJ10ThePayloadDigestIsOpaqueAndReturned(t *testing.T) {
	var r Registry
	id := r.Request(alice(), "user", "k1", bob(), 100)
	r.Fulfill(id, bob(), "sha256:not-a-thing-the-registry-interprets", 10, Accepted)
	if got := r.Get(id).PayloadDigest; got != "sha256:not-a-thing-the-registry-interprets" {
		t.Fatalf("payload digest: %s", got)
	}
}

func TestJ11CancelIsTheRequestersAndOnlyOnPending(t *testing.T) {
	var r Registry
	id := r.Request(alice(), "user", "k1", bob(), 100)
	expectRefusal(t, "unauthorized requester", func() { r.Cancel(id, bob()) })
	if r.Get(id).State != Pending {
		t.Fatalf("state moved on a refusal")
	}
	r.Cancel(id, alice())
	if r.Get(id).State != Canceled {
		t.Fatalf("state: want canceled, got %s", r.Get(id).State)
	}
	expectRefusal(t, "job is not pending", func() { r.Cancel(id, alice()) })
}

func TestJ12ExpiryNeedsTheDeadlineToHavePassed(t *testing.T) {
	var r Registry
	id := r.Request(alice(), "user", "k1", bob(), 100)
	expectRefusal(t, "deadline not reached", func() { r.Expire(id, 100) })
	r.Expire(id, 101)
	if r.Get(id).State != Expired {
		t.Fatalf("state: want expired, got %s", r.Get(id).State)
	}
}

func TestJ13TerminalStatesDoNotTransition(t *testing.T) {
	var r Registry
	id := r.Request(alice(), "user", "k1", bob(), 100)
	r.Cancel(id, alice())
	expectRefusal(t, "job is not pending", func() { r.Expire(id, 500) })
	expectRefusal(t, "job is not pending", func() { r.Fulfill(id, bob(), "d", 500, Canceled) })
	if r.Get(id).State != Canceled {
		t.Fatalf("state: want canceled, got %s", r.Get(id).State)
	}
}

func TestJ14OneJobReadsBackWhole(t *testing.T) {
	var r Registry
	id := r.Request(alice(), "user", "quote-me", bob(), 250)
	r.Fulfill(id, bob(), "sha256:abc", 20, Accepted)
	got := r.Get(id)
	if got.ID != id || got.Requester != alice() || got.Fulfiller != bob() ||
		got.DeadlineHeight != 250 || got.PayloadDigest != "sha256:abc" || got.State != Accepted {
		t.Fatalf("job read back incomplete: %+v", got)
	}
}

func TestJ15AnUnknownJobIsARefusalNotAnEmptyJob(t *testing.T) {
	var r Registry
	expectRefusal(t, "unknown request", func() { r.Get(1) })
	expectRefusal(t, "unknown request", func() { r.Get(0) })
	id := r.Request(alice(), "user", "k1", bob(), 100)
	expectRefusal(t, "unknown request", func() { r.Get(id + 1) })
}

func TestJ16AuthorityIsCheckedBeforeState(t *testing.T) {
	// A stranger learns nothing about a job by probing it: the same refusal comes back whether
	// the job is pending, accepted or canceled.
	var r Registry
	pending := r.Request(alice(), "user", "k1", bob(), 100)
	done := r.Request(alice(), "user", "k2", bob(), 100)
	r.Fulfill(done, bob(), "d", 10, Accepted)
	expectRefusal(t, "unauthorized fulfiller", func() { r.Fulfill(pending, carol(), "d", 10, Accepted) })
	expectRefusal(t, "unauthorized fulfiller", func() { r.Fulfill(done, carol(), "d", 10, Accepted) })
}
