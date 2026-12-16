package phase0_crossing

import (
	"testing"

	"chain"
)

// TestObserveCallers is MILESTONES 0.3's read: the same callee is called three ways and prints
// what it can see about each caller, so the difference between the immediately previous realm
// and the transaction origin is an observed value rather than a claim.
func TestObserveCallers(cur realm, t *testing.T) {
	user := chain.PackageAddress("gno.land/r/realm-ai-lab/test/user")
	outerPath := "gno.land/r/realm-ai-lab/test/outer"

	testing.SetRealm(testing.NewUserRealm(user))
	fromUser := Observe(cross(cur))
	t.Log("caller=user        " + render(fromUser))

	testing.SetRealm(testing.NewCodeRealm(outerPath))
	fromRealm := Observe(cross(cur))
	t.Log("caller=code realm  " + render(fromRealm))

	// A user call: the previous realm is the user realm, not a package.
	if !fromUser.IsUserCall || fromUser.PreviousPath != "" || fromUser.PreviousAddr != user.String() {
		t.Fatal("a user call must present the user realm as previous")
	}
	// A code realm call: the previous realm names the calling package, and its address is derived
	// from that package path rather than from the transaction signer.
	if fromRealm.IsUserCall || fromRealm.PreviousPath != outerPath {
		t.Fatal("a code realm call must present the calling package as previous")
	}
	if fromRealm.PreviousAddr != chain.PackageAddress(outerPath).String() {
		t.Fatal("the previous realm address must be the calling package's address")
	}
	if fromRealm.PreviousAddr == fromUser.PreviousAddr {
		t.Fatal("the calling package and the user must not share an address")
	}
	// An ephemeral (maketx run) realm cannot be assembled here: the compiler only allows `cur` or
	// `cross(rlm)` as a crossing argument, and SetRealm rejects a path that is not a package. Its
	// shape — /e/ path, signer's address — is observed on chain instead: COMPOSE D1 and the
	// realm-creates-job case.
	// In every case the callee's own realm is this package, not the caller's.
	if fromRealm.Self == fromRealm.Previous || fromRealm.SelfAddr == fromRealm.PreviousAddr {
		t.Fatal("callee and caller realms must stay distinct")
	}
}

func render(o Observation) string {
	return "previous=" + o.Previous +
		" previous_addr=" + o.PreviousAddr +
		" previous_path=" + o.PreviousPath +
		" is_user_call=" + boolString(o.IsUserCall) +
		" is_ephemeral=" + boolString(o.IsEphemeral) +
		" origin_caller=" + o.OriginCaller +
		" self=" + o.Self +
		" self_addr=" + o.SelfAddr
}

func boolString(value bool) string {
	if value {
		return "true"
	}
	return "false"
}
