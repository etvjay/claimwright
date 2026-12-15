package evidence

import (
	"fmt"
	"strconv"
	"strings"
	"testing"

	"chain"
)

const (
	matchAnswer    = "7b226465636973696f6e223a2022726576696577222c2022726561736f6e223a20225553475320746573742e227d"
	mismatchAnswer = "7b226465636973696f6e223a20226e6f5f726576696577222c2022726561736f6e223a20225553475320746573742e227d"
	testTimestamp  = "1797276480000"
)

func testAddress(name string) address {
	return chain.PackageAddress("gno.land/r/realm-ai-lab/test/" + name)
}

func expectPanic(t *testing.T, want string, fn func()) {
	// recover() cannot observe a panic raised in another realm, so the
	// contract abort is captured with revive, as upstream uassert does.
	r := revive(fn)
	if r == nil {
		t.Fatal("expected abort: " + want)
	}
	message := fmt.Sprint(r)
	if message != want {
		t.Fatal("wrong abort, wanted " + want + ", got " + message)
	}
}

func expectContains(t *testing.T, rendered string, want string) {
	if !strings.Contains(rendered, want) {
		t.Fatal("render missing " + want + " in " + rendered)
	}
}

func TestAuthorizationAndLifecycle(cur realm, t *testing.T) {
	requester := testAddress("requester")
	fulfiller := testAddress("fulfiller")
	other := testAddress("other")
	digest := strings.Repeat("a", 64)

	testing.SetHeight(100)
	testing.SetRealm(testing.NewUserRealm(requester))

	if lastID != 0 || accepted != 0 {
		t.Fatal("package state is not empty at test start")
	}

	testing.SetRealm(testing.NewCodeRealm("gno.land/r/realm-ai-lab/test/relay"))
	expectPanic(t, "caller must be the transaction signer", func() {
		Request(cross(cur), "", sourceM45, fulfiller.String(), 30)
	})

	testing.SetRealm(testing.NewUserRealm(requester))
	expectPanic(t, "invalid fulfiller address", func() {
		Request(cross(cur), "", sourceM45, "not-an-address", 30)
	})
	expectPanic(t, "invalid deadline", func() {
		Request(cross(cur), "", sourceM45, fulfiller.String(), 0)
	})
	expectPanic(t, "source not allowed", func() {
		Request(cross(cur), "", "https://example.com/feed.json", fulfiller.String(), 30)
	})

	windowed := Request(cross(cur), "window-1", sourceM45, fulfiller.String(), 30)
	expectContains(t, Render(strconv.Itoa(windowed)), "key=window-1")
	expectPanic(t, "window already requested", func() {
		Request(cross(cur), "window-1", sourceM45, fulfiller.String(), 30)
	})

	adapted := Request(cross(cur), "m25-1", sourceM25, fulfiller.String(), 30)
	expectContains(t, Render(strconv.Itoa(adapted)), "source="+sourceM25)
	expectContains(t, Render(strconv.Itoa(adapted)), "M2.5+ feed")

	first := Request(cross(cur), "", sourceM45, fulfiller.String(), 30)
	if first != adapted+1 {
		t.Fatal("expected job ids to increment by one")
	}
	rendered := Render(strconv.Itoa(first))
	expectContains(t, rendered, "state=pending")
	expectContains(t, rendered, "requester="+requester.String())
	expectContains(t, rendered, "fulfiller="+fulfiller.String())
	expectContains(t, rendered, "deadline_height=130")

	testing.SetRealm(testing.NewUserRealm(other))
	expectPanic(t, "unauthorized fulfiller", func() {
		Fulfill(cross(cur), first, digest, testTimestamp, digest, "fixture", "review", "review", matchAnswer)
	})

	testing.SetRealm(testing.NewUserRealm(fulfiller))
	expectPanic(t, "unknown request", func() {
		Fulfill(cross(cur), 99, digest, testTimestamp, digest, "fixture", "review", "review", matchAnswer)
	})
	expectPanic(t, "invalid digest", func() {
		Fulfill(cross(cur), first, "short", testTimestamp, digest, "fixture", "review", "review", matchAnswer)
	})

	Fulfill(cross(cur), first, digest, testTimestamp, digest, "fixture", "review", "review", matchAnswer)
	rendered = Render(strconv.Itoa(first))
	expectContains(t, rendered, "state=fulfilled")
	expectContains(t, rendered, "accepted=1")
	if accepted != 1 {
		t.Fatal("expected one accepted job")
	}

	expectPanic(t, "request is not pending", func() {
		Fulfill(cross(cur), first, digest, testTimestamp, digest, "fixture", "review", "review", matchAnswer)
	})

	testing.SetRealm(testing.NewUserRealm(requester))
	late := Request(cross(cur), "", sourceM45, fulfiller.String(), 1)
	testing.SkipHeights(2)
	testing.SetRealm(testing.NewUserRealm(fulfiller))
	expectPanic(t, "deadline passed", func() {
		Fulfill(cross(cur), late, digest, testTimestamp, digest, "fixture", "review", "review", matchAnswer)
	})

	testing.SetRealm(testing.NewUserRealm(other))
	Expire(cross(cur), late)
	expectContains(t, Render(strconv.Itoa(late)), "state=expired")
	testing.SetRealm(testing.NewUserRealm(fulfiller))
	expectPanic(t, "request is not pending", func() {
		Fulfill(cross(cur), late, digest, testTimestamp, digest, "fixture", "review", "review", matchAnswer)
	})

	testing.SetRealm(testing.NewUserRealm(requester))
	cancelable := Request(cross(cur), "", sourceM45, fulfiller.String(), 30)
	testing.SetRealm(testing.NewUserRealm(fulfiller))
	expectPanic(t, "only the requester may cancel", func() {
		Cancel(cross(cur), cancelable)
	})
	testing.SetRealm(testing.NewUserRealm(requester))
	Cancel(cross(cur), cancelable)
	expectContains(t, Render(strconv.Itoa(cancelable)), "state=canceled")
	testing.SetRealm(testing.NewUserRealm(fulfiller))
	expectPanic(t, "request is not pending", func() {
		Fulfill(cross(cur), cancelable, digest, testTimestamp, digest, "fixture", "review", "review", matchAnswer)
	})

	testing.SetRealm(testing.NewUserRealm(requester))
	disagreeing := Request(cross(cur), "", sourceM45, fulfiller.String(), 30)
	testing.SetRealm(testing.NewUserRealm(fulfiller))
	expectPanic(t, "invalid source timestamp", func() {
		Fulfill(cross(cur), disagreeing, digest, "123", digest, "fixture", "review", "review", matchAnswer)
	})
	expectPanic(t, "invalid decision", func() {
		Fulfill(cross(cur), disagreeing, digest, testTimestamp, digest, "fixture", "maybe", "review", matchAnswer)
	})
	expectPanic(t, "invalid source mode", func() {
		Fulfill(cross(cur), disagreeing, digest, testTimestamp, digest, "production", "review", "review", matchAnswer)
	})
	expectPanic(t, "invalid answer encoding", func() {
		Fulfill(cross(cur), disagreeing, digest, testTimestamp, digest, "fixture", "review", "review", "abc")
	})
	Fulfill(cross(cur), disagreeing, digest, testTimestamp, digest, "fixture", "review", "no_review", mismatchAnswer)
	rendered = Render(strconv.Itoa(disagreeing))
	expectContains(t, rendered, "state=disputed")
	expectContains(t, rendered, "independent=review")
	expectContains(t, rendered, "model_decision=no_review")
	if accepted != 1 {
		t.Fatal("a disagreement must not increment accepted")
	}

	testing.SetRealm(testing.NewUserRealm(requester))
	agreeing := Request(cross(cur), "", sourceM45, fulfiller.String(), 30)
	testing.SetRealm(testing.NewUserRealm(fulfiller))
	Fulfill(cross(cur), agreeing, digest, testTimestamp, digest, "fixture", "review", "review", matchAnswer)
	expectContains(t, Render(strconv.Itoa(agreeing)), "state=fulfilled")
	if accepted != 2 {
		t.Fatal("expected two accepted jobs")
	}

	consumerPath := "gno.land/r/realm-ai-lab/test/consumer"
	consumer := chain.PackageAddress(consumerPath)

	testing.SetRealm(testing.NewCodeRealm(consumerPath))
	expectPanic(t, "caller must be the transaction signer", func() {
		Request(cross(cur), "", sourceM45, fulfiller.String(), 30)
	})

	testing.SetRealm(testing.NewUserRealm(requester))
	expectPanic(t, "caller must be a realm", func() {
		RequestFromRealm(cross(cur), "", sourceM45, fulfiller.String(), 30)
	})

	testing.SetRealm(testing.NewCodeRealm(consumerPath))
	realmJob := RequestFromRealm(cross(cur), "", sourceM45, fulfiller.String(), 30)
	expectContains(t, Render(strconv.Itoa(realmJob)), "requester="+consumer.String())
	expectContains(t, Render(strconv.Itoa(realmJob)), "requester_kind=realm")
	expectContains(t, Render(strconv.Itoa(agreeing)), "requester_kind=user")
	if Status(cross(cur), realmJob).State != "pending" {
		t.Fatal("expected pending status for the realm job")
	}

	testing.SetRealm(testing.NewUserRealm(fulfiller))
	Fulfill(cross(cur), realmJob, digest, testTimestamp, digest, "fixture", "review", "review", matchAnswer)
	testing.SetRealm(testing.NewCodeRealm(consumerPath))
	final := Status(cross(cur), realmJob)
	if final.State != "fulfilled" || final.SourceDigest != digest || final.Independent != "review" {
		t.Fatal("unexpected realm job status after fulfillment")
	}

	if Render("99") != "not found" {
		t.Fatal("expected not found for an unknown id")
	}
	if Render("") != Render(strconv.Itoa(realmJob)) {
		t.Fatal("empty render should show the latest job")
	}
}
