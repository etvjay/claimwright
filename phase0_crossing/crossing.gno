package phase0_crossing

import (
	"chain/runtime/unsafe"
)

// Observation records what a callee can see about who called it. Phase 0.3 asks for the
// difference between the immediately previous realm and the transaction origin, so both are
// read here rather than inferred.
type Observation struct {
	Previous     string
	PreviousAddr string
	PreviousPath string
	IsUserCall   bool
	IsEphemeral  bool
	OriginCaller string
	Self         string
	SelfAddr     string
}

func Observe(cur realm) Observation {
	previous := cur.Previous()
	observation := Observation{
		Previous:     previous.String(),
		PreviousAddr: previous.Address().String(),
		PreviousPath: previous.PkgPath(),
		IsUserCall:   previous.IsUserCall(),
		IsEphemeral:  previous.IsEphemeral(),
		Self:         cur.String(),
		SelfAddr:     cur.Address().String(),
	}
	// The origin is an unsafe read on purpose: it is the transaction's EOA, not the caller.
	observation.OriginCaller = unsafe.OriginCaller().String()
	return observation
}
