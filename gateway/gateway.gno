package gateway

import "strconv"

var id int
var state string
var result string
var accepted int

func Request(_ realm) int {
	if state == "pending" {
		panic("request already pending")
	}
	id++
	state = "pending"
	result = ""
	return id
}

func Fulfill(_ realm, requestID int, answer string) {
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
