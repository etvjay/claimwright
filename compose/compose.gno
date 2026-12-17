// Package compose is a realm that asks another realm for work, and survives the second request
// being refused.
//
// It exists to make one claim checkable: a composed step that fails must not take the step that
// succeeded down with it. On this chain a refusal is a panic, and a panic reverts the whole
// transaction, so the failing step cannot be attempted-then-caught. The only way to keep the first
// job is to ask whether the second can be made before making it, and to hand the answer back as a
// value. That is what Start does, and what its refusal string says.
package compose

import (
	evidence "gno.land/r/realm-ai-lab/evidence"
)

// Start opens a parent job on the calling realm's own authority, then tries to open a child.
//
// The parent is always created: the realm asks for it as a realm, never as the user who signed the
// transaction, so no user key is spent and the requester recorded on chain is this package's
// address. When followKey is taken, the child is not created and the reason comes back in the third
// return value while the parent stands.
func Start(cur realm, key, followKey, sources, fulfiller string, deadline int) (int, int, string) {
	if !cur.Previous().IsUserCall() {
		panic("caller must be the transaction signer")
	}
	parent := evidence.RequestFromRealm(cross(cur), key, sources, fulfiller, deadline)
	if followKey == "" {
		return parent, 0, ""
	}
	if !evidence.KeyAvailable(cross(cur), followKey) {
		return parent, 0, "window already requested"
	}
	child := evidence.RequestFromRealm(cross(cur), followKey, sources, fulfiller, deadline)
	return parent, child, ""
}

// State reads one job's state back through the same edge it was created on.
func State(cur realm, id int) string {
	return evidence.Status(cross(cur), id).State
}

// Requester reads who the job says asked for it, which is how a consumer proves that the realm
// asked on its own behalf rather than borrowing the signer.
func Requester(cur realm, id int) (string, string) {
	status := evidence.Status(cross(cur), id)
	return status.Requester, status.RequesterKind
}
