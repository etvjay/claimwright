package approvals

import "testing"

const (
	alpha    = address("g1jg8mtutu9khhfwc4nxmuhcpftf0pajdhfvsqf5")
	beta     = address("g1next25ddd76pqu3gdjq2m55gkmfhyrr9pvs4sm")
	outsider = address("g1y6y2pvz3z5k8h4xw9k7m2r0t5v3s1q8u6p4n2l")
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

func twoOfTwo() Proposal {
	return NewProposal("p1", alpha, []address{alpha, beta}, 2)
}

func TestA1TheSetAndTheThresholdAreCheckedAtConstruction(t *testing.T) {
	expectPanic(t, "a proposal needs an id", func() {
		NewProposal("", alpha, []address{alpha}, 1)
	})
	expectPanic(t, "at least one approver", func() { NewProposal("p", alpha, nil, 1) })
	expectPanic(t, "names the same address twice", func() {
		NewProposal("p", alpha, []address{alpha, alpha}, 2)
	})
	expectPanic(t, "below one approval", func() {
		NewProposal("p", alpha, []address{alpha}, 0)
	})
	expectPanic(t, "cannot be met by", func() {
		NewProposal("p", alpha, []address{alpha, beta}, 3)
	})
}

func TestA2AnOutsiderIsRefused(t *testing.T) {
	expectPanic(t, "caller is not an approver", func() { twoOfTwo().Approve(outsider) })
}

func TestA3AProposerNotNamedCannotSelfApprove(t *testing.T) {
	proposal := NewProposal("p2", outsider, []address{alpha, beta}, 2)
	expectPanic(t, "proposer may not self-approve", func() { proposal.Approve(outsider) })
	// Named as an approver, the same address may approve: the rule is about the set, not the role.
	named := NewProposal("p3", alpha, []address{alpha, beta}, 2)
	if got := named.Approve(alpha).Count(); got != 1 {
		t.Fatalf("a named proposer should be able to approve, count was %d", got)
	}
}

func TestA4OneApprovalIsNotEnough(t *testing.T) {
	proposal := twoOfTwo().Approve(alpha)
	if got := proposal.State(); got != Pending {
		t.Fatalf("one of two: wanted %s, got %s", Pending, got)
	}
	expectPanic(t, "need 2 approvals, have 1", func() { proposal.Execute() })
	ready := proposal.Approve(beta)
	if got := ready.State(); got != Approved {
		t.Fatalf("two of two: wanted %s, got %s", Approved, got)
	}
}

func TestA5RevocationDropsTheCountAndADoubleRevokeIsRefused(t *testing.T) {
	ready := twoOfTwo().Approve(alpha).Approve(beta)
	back := ready.Revoke(beta)
	if got := back.Count(); got != 1 {
		t.Fatalf("after revoking one approval the count should be 1, was %d", got)
	}
	expectPanic(t, "need 2 approvals, have 1", func() { back.Execute() })
	expectPanic(t, "caller has not approved", func() { back.Revoke(beta) })
}

func TestA6ExecutionIsFinal(t *testing.T) {
	done := twoOfTwo().Approve(alpha).Approve(beta).Execute()
	if got := done.State(); got != Executed {
		t.Fatalf("wanted %s, got %s", Executed, got)
	}
	expectPanic(t, "proposal was already executed", func() { done.Execute() })
	expectPanic(t, "proposal was already executed", func() { done.Revoke(beta) })
	expectPanic(t, "proposal was already executed", func() { done.Approve(alpha) })
}

func TestA7ApprovingACopyDoesNotApproveTheOriginal(t *testing.T) {
	original := twoOfTwo()
	copied := original.Approve(alpha)
	if original.Count() != 0 {
		t.Fatalf("the original gained an approval through the copy: count %d", original.Count())
	}
	if copied.Count() != 1 {
		t.Fatalf("the copy did not gain the approval: count %d", copied.Count())
	}
	again := copied.Approve(beta)
	if copied.Count() != 1 {
		t.Fatalf("appending to the copy changed the earlier copy: count %d", copied.Count())
	}
	if again.Count() != 2 {
		t.Fatalf("the new value should carry two approvals, carries %d", again.Count())
	}
}
