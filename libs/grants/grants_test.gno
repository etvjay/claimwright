package grants

import "testing"

const (
	subject = address("g1jg8mtutu9khhfwc4nxmuhcpftf0pajdhfvsqf5")
	granter = address("g1next25ddd76pqu3gdjq2m55gkmfhyrr9pvs4sm")
)

func expectPanic(t *testing.T, want string, fn func()) {
	t.Helper()
	defer func() {
		recovered := recover()
		if recovered == nil {
			t.Fatalf("expected a refusal containing %q, nothing was refused", want)
		}
		message := ""
		switch value := recovered.(type) {
		case string:
			message = value
		default:
			message = "non-string panic"
		}
		if !contains(message, want) {
			t.Fatalf("expected %q, got %q", want, message)
		}
	}()
	fn()
}

func contains(haystack, needle string) bool {
	if len(needle) == 0 {
		return true
	}
	for i := 0; i+len(needle) <= len(haystack); i++ {
		if haystack[i:i+len(needle)] == needle {
			return true
		}
	}
	return false
}

func TestG1AGrantNeedsAScope(t *testing.T) {
	expectPanic(t, "a grant needs a scope", func() { New(subject, "", granter, 10) })
}

func TestG2AGrantNeedsAnExpiry(t *testing.T) {
	expectPanic(t, "an expiry height above zero", func() { New(subject, "read", granter, 0) })
	expectPanic(t, "an expiry height above zero", func() { New(subject, "read", granter, -4) })
}

func TestG3StatusFollowsTheHeight(t *testing.T) {
	grant := New(subject, "read:usgs", granter, 10)
	if got := grant.Status(9); got != Active {
		t.Fatalf("at height 9 wanted %s, got %s", Active, got)
	}
	if got := grant.Status(10); got != Expired {
		t.Fatalf("at height 10 wanted %s, got %s", Expired, got)
	}
	if got := grant.Status(99); got != Expired {
		t.Fatalf("at height 99 wanted %s, got %s", Expired, got)
	}
}

func TestG4ConsumeRefusesWithTheHeightThatDecided(t *testing.T) {
	grant := New(subject, "read:usgs", granter, 10)
	grant.Consume(9)
	expectPanic(t, "grant expired at height 10", func() { grant.Consume(10) })
}

func TestG5RevocationWinsOverExpiry(t *testing.T) {
	grant := New(subject, "read:usgs", granter, 10).Revoke(4)
	if got := grant.Status(9); got != Revoked {
		t.Fatalf("revoked before expiry: wanted %s, got %s", Revoked, got)
	}
	if got := grant.Status(99); got != Revoked {
		t.Fatalf("revoked and expired: wanted %s (the earlier fact), got %s", Revoked, got)
	}
	expectPanic(t, "grant was revoked at height 4", func() { grant.Consume(9) })
}

func TestG6RevokingTwiceIsRefused(t *testing.T) {
	grant := New(subject, "read:usgs", granter, 10).Revoke(4)
	expectPanic(t, "grant was already revoked at height 4", func() { grant.Revoke(5) })
	expectPanic(t, "a revocation needs a height above zero", func() {
		New(subject, "read:usgs", granter, 10).Revoke(0)
	})
}

func TestG7TheSameAuthorityIsRecognised(t *testing.T) {
	first := New(subject, "read:usgs", granter, 10)
	second := New(subject, "read:usgs", granter, 40)
	if !first.Same(second) {
		t.Fatalf("the same subject, scope and granter is the same grant regardless of expiry")
	}
	if first.Same(New(subject, "read:noaa", granter, 10)) {
		t.Fatalf("a different scope is a different grant")
	}
}
