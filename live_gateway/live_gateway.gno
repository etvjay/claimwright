package livegateway

import "strconv"

var id int
var state string
var prompt string
var model string
var result string
var accepted int
var fulfiller address

// Request opens a job and names the only address that may fulfil it, so a
// fulfilment from any other funded account is refused rather than recorded.
func Request(cur realm, text string, worker string) int {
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
	if len(text) == 0 || len(text) > 200 {
		panic("invalid prompt length")
	}
	for i := 0; i < len(text); i++ {
		c := text[i]
		if !((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
			(c >= '0' && c <= '9') || c == ' ' || c == ':' || c == '.' ||
			c == '?' || c == '!' || c == '-') {
			panic("invalid prompt character")
		}
	}
	id++
	state = "pending"
	fulfiller = target
	prompt = text
	model = ""
	result = ""
	return id
}

func Fulfill(cur realm, requestID int, actualModel string, answerHex string) {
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
	if actualModel != "openai/gpt-4.1-nano" {
		panic("unexpected model")
	}
	if len(answerHex) == 0 || len(answerHex) > 1024 || len(answerHex)%2 != 0 {
		panic("invalid result length")
	}
	for i := 0; i < len(answerHex); i++ {
		c := answerHex[i]
		if !((c >= 'a' && c <= 'f') || (c >= '0' && c <= '9')) {
			panic("invalid result encoding")
		}
	}
	result = answerHex
	model = actualModel
	state = "fulfilled"
	accepted++
}

func Render(_ string) string {
	return "id=" + strconv.Itoa(id) + "\nstate=" + state + "\nprompt=" + prompt +
		"\nmodel=" + model + "\nresult_hex=" + result +
		"\naccepted=" + strconv.Itoa(accepted)
}
