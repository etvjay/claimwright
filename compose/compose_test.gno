package compose

import (
	"fmt"
	"testing"

	"chain"

	evidence "gno.land/r/realm-ai-lab/evidence"
)

const (
	source        = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_day.geojson"
	consumerPath  = "gno.land/r/realm-ai-lab/compose"
	signerPath    = "gno.land/r/realm-ai-lab/test/elsewhere"
	strangerRealm = "gno.land/r/realm-ai-lab/test/stranger-realm"
)

func workerAddr() string {
	return chain.PackageAddress("gno.land/r/realm-ai-lab/test/worker").String()
}

func userAddr() address { return chain.PackageAddress("gno.land/r/realm-ai-lab/test/user") }

func consumerAddr() address { return chain.PackageAddress(consumerPath) }

func expectPanic(t *testing.T, want string, fn func()) {
	raised := revive(fn)
	if raised == nil {
		t.Fatal("expected abort: " + want)
	}
	if message := fmt.Sprint(raised); message != want {
		t.Fatal("wrong abort, wanted " + want + ", got " + message)
	}
}

// TestC1ComposedPairIsCreatedOnTheRealmsOwnAuthority is the realm -> job -> realm edge: the user
// signs, the realm asks for both jobs, and the chain records the realm as the requester with the
// kind that says so rather than the address of whoever paid the fee.
func TestC1ComposedPairIsCreatedOnTheRealmsOwnAuthority(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(userAddr()))
	parent, child, refusal := Start(cross(cur), "compose-parent-1", "compose-child-1", source, workerAddr(), 40)
	if refusal != "" {
		t.Fatal("unexpected refusal: " + refusal)
	}
	if parent == 0 || child == 0 || child <= parent {
		t.Fatalf("expected two ordered jobs, got parent=%d child=%d", parent, child)
	}
	requester, kind := Requester(cross(cur), parent)
	if requester != consumerAddr().String() {
		t.Fatalf("parent requester is %q, want the compose realm %q", requester, consumerAddr().String())
	}
	if kind != "realm" {
		t.Fatalf("parent requester kind is %q, want realm", kind)
	}
	if state := State(cross(cur), parent); state != "pending" {
		t.Fatalf("parent state is %q, want pending", state)
	}
}

// TestC2RefusedChildLeavesTheParentStanding is the job -> job edge: the second request is refused,
// the refusal comes back as a value, and the first job is still there afterwards. A panic would have
// reverted both, which is why the child is asked about before it is requested.
func TestC2RefusedChildLeavesTheParentStanding(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(userAddr()))
	first, _, refusal := Start(cross(cur), "compose-taken-1", "", source, workerAddr(), 40)
	if refusal != "" || first == 0 {
		t.Fatalf("setup job was not created: id=%d refusal=%q", first, refusal)
	}
	parent, child, refusal := Start(cross(cur), "compose-parent-2", "compose-taken-1", source, workerAddr(), 40)
	if refusal != "window already requested" {
		t.Fatalf("refusal is %q, want %q", refusal, "window already requested")
	}
	if child != 0 {
		t.Fatalf("a refused child reported id %d, want 0", child)
	}
	if parent == 0 {
		t.Fatal("the parent was not created")
	}
	if state := State(cross(cur), parent); state != "pending" {
		t.Fatalf("parent state is %q after the child was refused, want pending", state)
	}
}

// TestC3OnlyAUserMayStartAComposition keeps the entry point from being a way for one realm to spend
// another's authority: the realm that starts a composition is the realm the chain records.
func TestC3OnlyAUserMayStartAComposition(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewCodeRealm(strangerRealm))
	expectPanic(t, "caller must be the transaction signer", func() {
		Start(cross(cur), "compose-realm-entry-1", "", source, workerAddr(), 40)
	})
}

// TestC4SignerAuthorityCannotCrossIsTheRefusalThatMatters: a realm calling the evidence realm's
// user-only entry points is refused by name, on both a write that opens a job and a write that
// cancels one. The boundary is checked by the callee, not promised by the caller.
func TestC4SignerAuthorityCannotCross(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewUserRealm(userAddr()))
	id, _, _ := Start(cross(cur), "compose-user-job-1", "", source, workerAddr(), 40)

	testing.SetRealm(testing.NewCodeRealm(strangerRealm))
	expectPanic(t, "caller must be the transaction signer", func() {
		evidence.Request(cross(cur), "compose-borrowed-key-1", source, workerAddr(), 40)
	})
	expectPanic(t, "caller must be the transaction signer", func() {
		evidence.Cancel(cross(cur), id)
	})
	testing.SetRealm(testing.NewUserRealm(userAddr()))
	if state := State(cross(cur), id); state != "pending" {
		t.Fatalf("the user's job is %q after a realm tried to cancel it, want pending", state)
	}
}

// TestC5KeyAvailabilityIsReadableButInert: the predicate a composing realm needs answers without
// recording anything, so asking it cannot be mistaken for a request.
func TestC5KeyAvailabilityIsReadableButInert(cur realm, t *testing.T) {
	testing.SetRealm(testing.NewCodeRealm(consumerPath))
	if !evidence.KeyAvailable(cross(cur), "compose-free-key-1") {
		t.Fatal("a key nobody has used is reported as taken")
	}
	testing.SetRealm(testing.NewUserRealm(userAddr()))
	Start(cross(cur), "compose-free-key-1", "", source, workerAddr(), 40)
	testing.SetRealm(testing.NewCodeRealm(consumerPath))
	if evidence.KeyAvailable(cross(cur), "compose-free-key-1") {
		t.Fatal("a spent key is reported as available")
	}
	if evidence.KeyAvailable(cross(cur), "not a key!") {
		t.Fatal("an invalid key is reported as available")
	}
}
