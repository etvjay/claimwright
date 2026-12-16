package gateway

import "strconv"

var id int
var state string
var result string
var accepted int
var fulfiller address

// Request opens a job and names the only address that may fulfil it, so a
// fulfilment from any other funded account is refused rather than recorded.
func Request(cur realm, worker string) int {
	if !cur.Previous().IsUserCall() {
		panic("caller must be the transaction signer")
	}
	target := address(worker)
	if !target.IsValid() {
		panic("invalid fulfiller address")
	}
	if state == "pending" {
		panic("request already pending")
	}
	id++
	state = "pending"
	fulfiller = target
	result = ""
	return id
}

func Fulfill(cur realm, requestID int, answer string) {
	caller := cur.Previous()
	if !caller.IsUserCall() {
		panic("caller must be the transaction signer")
	}
	if caller.Address() != fulfiller {
		panic("unauthorized fulfiller")
	}
	if requestID != id {
		panic("wrong request")
	}
	if state != "pending" {
		panic("request is not pending")
	}
	if answer != "fixture-ai-and-data" {
		panic("unexpected fixture result")
	}
	result = answer
	state = "fulfilled"
	accepted++
}

func Render(_ string) string {
	return "id=" + strconv.Itoa(id) + " state=" + state + " result=" + result + " accepted=" + strconv.Itoa(accepted)
}
