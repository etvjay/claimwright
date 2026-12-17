package disputes

import "testing"

const (
	opener      = address("g1jg8mtutu9khhfwc4nxmuhcpftf0pajdhfvsqf5")
	adjudicator = address("g1next25ddd76pqu3gdjq2m55gkmfhyrr9pvs4sm")
	outsider    = address("g1y6y2pvz3z5k8h4xw9k7m2r0t5v3s1q8u6p4n2l")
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

func raised() Dispute {
	return New("the report was late", opener, adjudicator, "sha256:abc", 100)
}

func TestD1ADisputeNeedsTheThreeFacts(t *testing.T) {
	expectPanic(t, "needs a claim", func() {
		New("", opener, adjudicator, "sha256:abc", 100)
	})
	expectPanic(t, "digest of the reason", func() {
		New("late", opener, adjudicator, "", 100)
	})
	expectPanic(t, "one adjudicator", func() {
		New("late", opener, address(""), "sha256:abc", 100)
	})
	expectPanic(t, "deadline height above zero", func() {
		New("late", opener, adjudicator, "sha256:abc", 0)
	})
}

func TestD2OnlyTheAdjudicatorResolves(t *testing.T) {
	expectPanic(t, "caller is not the adjudicator", func() {
		raised().Resolve(outsider, Upheld, 50)
	})
	expectPanic(t, "caller is not the adjudicator", func() {
		raised().Resolve(opener, Upheld, 50)
	})
}

func TestD3TheOutcomeIsOneOfTwo(t *testing.T) {
	expectPanic(t, "an outcome is upheld or dismissed, not undecided", func() {
		raised().Resolve(adjudicator, Undecided, 50)
	})
	expectPanic(t, "an outcome is upheld or dismissed, not maybe", func() {
		raised().Resolve(adjudicator, "maybe", 50)
	})
}

func TestD4TheDeadlineClosesTheAdjudicatorsDoor(t *testing.T) {
	if got := raised().Resolve(adjudicator, Upheld, 100).State(); got != Resolved {
		t.Fatalf("at the deadline the adjudicator may still decide: wanted %s, got %s", Resolved, got)
	}
	expectPanic(t, "deadline passed at height 100", func() {
		raised().Resolve(adjudicator, Upheld, 101)
	})
}

func TestD5ATimeoutIsRecordedAsNobodyDeciding(t *testing.T) {
	closed := raised().CloseUnresolved(outsider, 101)
	if got := closed.State(); got != Undecided {
		t.Fatalf("wanted %s, got %s", Undecided, got)
	}
	if closed.ClosedBy != outsider {
		t.Fatalf("the closer should be recorded, got %s", closed.ClosedBy)
	}
	if closed.Outcome == Dismissed {
		t.Fatalf("a timeout must never look like the adjudicator dismissing the claim")
	}
	expectPanic(t, "the deadline has not passed", func() { raised().CloseUnresolved(outsider, 100) })
	expectPanic(t, "dispute is already resolved", func() { closed.CloseUnresolved(outsider, 200) })
	expectPanic(t, "dispute is already resolved", func() {
		closed.Resolve(adjudicator, Upheld, 200)
	})
}
