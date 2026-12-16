package livegateway

import (
	"fmt"
	"strings"
	"testing"

	"chain"
)

const testPrompt = "Report the fixture value."

func testAddress(name string) address {
	return chain.PackageAddress("gno.land/r/realm-ai-lab/test/" + name)
}

func expectPanic(t *testing.T, want string, fn func()) {
	// recover() cannot see a panic raised in another realm; revive can.
	captured := revive(fn)
	if captured == nil {
		t.Fatal("expected abort: " + want)
	}
	if message := fmt.Sprint(captured); message != want {
		t.Fatal("wrong abort, wanted " + want + ", got " + message)
	}
}

func TestFulfillerIsNamedAndRequired(cur realm, t *testing.T) {
	requester := testAddress("requester")
	worker := testAddress("worker")
	outsider := testAddress("outsider")

	testing.SetRealm(testing.NewCodeRealm("gno.land/r/realm-ai-lab/test/relay"))
	expectPanic(t, "caller must be the transaction signer", func() {
		Request(cross(cur), testPrompt, worker.String())
	})

	testing.SetRealm(testing.NewUserRealm(requester))
	if got := Request(cross(cur), testPrompt, worker.String()); got != 1 {
		t.Fatal("expected request 1")
	}

	testing.SetRealm(testing.NewUserRealm(outsider))
	expectPanic(t, "unauthorized fulfiller", func() {
		Fulfill(cross(cur), 1, "openai/gpt-4.1-nano", "68656c6c6f")
	})
	if got := Render(""); !strings.Contains(got, "state=pending") {
		t.Fatal("an unauthorized attempt changed state: " + got)
	}

	testing.SetRealm(testing.NewUserRealm(worker))
	Fulfill(cross(cur), 1, "openai/gpt-4.1-nano", "68656c6c6f")
	got := Render("")
	if !strings.Contains(got, "state=fulfilled") || !strings.Contains(got, "accepted=1") ||
		!strings.Contains(got, "result_hex=68656c6c6f") {
		t.Fatal("the named fulfiller did not settle the job: " + got)
	}
}
