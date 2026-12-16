package gateway

import (
	"fmt"
	"testing"

	"chain"
)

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
		Request(cross(cur), worker.String())
	})

	testing.SetRealm(testing.NewUserRealm(requester))
	if got := Request(cross(cur), worker.String()); got != 1 {
		t.Fatal("expected request 1")
	}

	// A funded account that was not named cannot fulfil, and the pending job is
	// untouched by the attempt.
	testing.SetRealm(testing.NewUserRealm(outsider))
	expectPanic(t, "unauthorized fulfiller", func() {
		Fulfill(cross(cur), 1, "fixture-ai-and-data")
	})
	if got := Render(""); got != "id=1 state=pending result= accepted=0" {
		t.Fatal("an unauthorized attempt changed state: " + got)
	}

	testing.SetRealm(testing.NewUserRealm(worker))
	Fulfill(cross(cur), 1, "fixture-ai-and-data")
	if got := Render(""); got != "id=1 state=fulfilled result=fixture-ai-and-data accepted=1" {
		t.Fatal("the named fulfiller did not settle the job: " + got)
	}
}
