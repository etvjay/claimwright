package evidence

import "testing"

const (
	good = "sha256:592fa44c4f6d514be714daba8e3c9eb7c141b5d3b46f7a33f04163211478103c"
	other = "sha256:403fdcfff903be73fbfe124d876f634d51c8a6d0ce4834b552f677170f526616"
)

func expectPanic(t *testing.T, want string, fn func()) {
	t.Helper()
	defer func() {
		recovered := recover()
		if recovered == nil {
			t.Fatalf("expected a refusal containing %q, nothing was refused", want)
		}
		message, _ := recovered.(string)
		if !contains(message, want) {
			t.Fatalf("expected %q, got %q", want, message)
		}
	}()
	fn()
}

func contains(haystack, needle string) bool {
	for i := 0; i+len(needle) <= len(haystack); i++ {
		if haystack[i:i+len(needle)] == needle {
			return true
		}
	}
	return len(needle) == 0
}

func TestE1ADigestHasOneShape(t *testing.T) {
	expectPanic(t, "a digest is sha256: followed by 64 hex characters", func() {
		Bind("the feed", "592fa44c", 1, true)
	})
	expectPanic(t, "a digest is sha256:", func() {
		Bind("the feed", "md5:592fa44c4f6d514be714daba8e3c9eb7c141b5d3b46f7a33f04163211478103c", 1, true)
	})
	// Uppercase hex is still hex: the shape is the rule, not the case.
	Bind("the feed", "sha256:592FA44C4F6D514BE714DABA8E3C9EB7C141B5D3B46F7A33F04163211478103C", 1, true)
}

func TestE2ADecisionClaimCannotBeSilent(t *testing.T) {
	expectPanic(t, "a decision claim needs at least one citation", func() {
		Bind("the decision", good, 0, true)
	})
	// A non-decision claim may cite nothing: a snapshot is not a decision.
	if got := Bind("the snapshot", good, 0, false).State(); got != Bound {
		t.Fatalf("wanted %s, got %s", Bound, got)
	}
	expectPanic(t, "a citation count cannot be negative", func() {
		Bind("the snapshot", good, -1, false)
	})
}

func TestE3CheckRefusesADifferentDigestAndNamesBoth(t *testing.T) {
	claim := Bind("the feed", good, 1, false)
	claim.Check(good)
	expectPanic(t, "claim was bound to "+good+", not "+other, func() { claim.Check(other) })
}

func TestE4AnUnboundClaimCannotCheck(t *testing.T) {
	empty := Claim{}
	expectPanic(t, "claim was never bound", func() { empty.Check(good) })
	if got := empty.State(); got != Unbound {
		t.Fatalf("wanted %s, got %s", Unbound, got)
	}
}

func TestE5TheClaimKeepsItsCitations(t *testing.T) {
	claim := Bind("the decision", good, 2, true)
	if claim.Citations != 2 || !claim.Decision {
		t.Fatalf("the claim lost its facts: %d citations, decision %v",
			claim.Citations, claim.Decision)
	}
}
