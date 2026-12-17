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

func TestSourceCannotForgeAFieldLine(cur realm, t *testing.T) {
	requester := testAddress("requester")
	fulfiller := testAddress("fulfiller")
	testing.SetHeight(100)
	testing.SetRealm(testing.NewUserRealm(requester))
	base := sourcePrefix + "v1.0/summary/4.5_day.geojson"
	// Render writes one key=value line per field, so a newline inside a source
	// would forge a second line: state=fulfilled, accepted=1, anything.
	forged := []string{
		base + "\nstate=fulfilled",
		base + "\r\nstate=fulfilled",
		base + " state=fulfilled",
		base + "\tstate=fulfilled",
		" " + base,
	}
	for i := 0; i < len(forged); i++ {
		if validSource(forged[i]) {
			t.Fatal("validSource accepted a forged source")
		}
	}
	if !validSource(base) {
		t.Fatal("validSource refused a legitimate source")
	}
	expectPanic(t, "source not allowed", func() {
		Request(cross(cur), "", forged[0], fulfiller.String(), 30)
	})
	if reg.Count() != 0 {
		t.Fatal("a refused request created a job")
	}
	if strings.Contains(Render(""), "state=fulfilled") {
		t.Fatal("a refused request forged a render line")
	}
}

func TestAuthorizationAndLifecycle(cur realm, t *testing.T) {
	requester := testAddress("requester")
	fulfiller := testAddress("fulfiller")
	other := testAddress("other")
	digest := strings.Repeat("a", 64)
	digest2 := strings.Repeat("c", 64)
	promptDigest := strings.Repeat("b", 64)
	m45 := sourcePrefix + "v1.0/summary/4.5_day.geojson"
	m25 := sourcePrefix + "v1.0/summary/2.5_day.geojson"

	testing.SetHeight(100)
	testing.SetRealm(testing.NewUserRealm(requester))

	if reg.Count() != 0 || accepted != 0 {
		t.Fatal("package state is not empty at test start")
	}

	testing.SetRealm(testing.NewCodeRealm("gno.land/r/realm-ai-lab/test/relay"))
	expectPanic(t, "caller must be the transaction signer", func() {
		Request(cross(cur), "", m45, fulfiller.String(), 30)
	})

	testing.SetRealm(testing.NewUserRealm(requester))
	expectPanic(t, "invalid fulfiller address", func() {
		Request(cross(cur), "", m45, "not-an-address", 30)
	})
	expectPanic(t, "invalid deadline", func() {
		Request(cross(cur), "", m45, fulfiller.String(), 0)
	})
	expectPanic(t, "source not allowed", func() {
		Request(cross(cur), "", "https://example.com/feed.json", fulfiller.String(), 30)
	})
	expectPanic(t, "duplicate source", func() {
		Request(cross(cur), "", m45+","+m45, fulfiller.String(), 30)
	})
	expectPanic(t, "source count must be between 1 and 3", func() {
		Request(cross(cur), "", m45+","+m25+","+m45+","+m25, fulfiller.String(), 30)
	})

	windowed := Request(cross(cur), "window-1", m45, fulfiller.String(), 30)
	expectContains(t, Render(strconv.Itoa(windowed)), "key=window-1")
	expectContains(t, Render(strconv.Itoa(windowed)), "source_count=1")
	expectContains(t, Render(strconv.Itoa(windowed)), "source_1="+m45)
	expectPanic(t, "window already requested", func() {
		Request(cross(cur), "window-1", m45, fulfiller.String(), 30)
	})

	adapted := Request(cross(cur), "two-feeds", m45+","+m25, fulfiller.String(), 30)
	expectContains(t, Render(strconv.Itoa(adapted)), "source_count=2")
	expectContains(t, Render(strconv.Itoa(adapted)), "source_2="+m25)

	first := Request(cross(cur), "", m45, fulfiller.String(), 30)
	if first != adapted+1 {
		t.Fatal("expected job ids to increment by one")
	}
	rendered := Render(strconv.Itoa(first))
	expectContains(t, rendered, "state=pending")
	expectContains(t, rendered, "requester="+requester.String())
	expectContains(t, rendered, "fulfiller="+fulfiller.String())
	expectContains(t, rendered, "deadline_height=130")
	expectContains(t, rendered, "citation_count=0")

	testing.SetRealm(testing.NewUserRealm(other))
	expectPanic(t, "unauthorized fulfiller", func() {
		Fulfill(cross(cur), first, digest, testTimestamp, promptDigest, "fixture", "review", "review", 1, matchAnswer)
	})

	testing.SetRealm(testing.NewUserRealm(fulfiller))
	expectPanic(t, "unknown request", func() {
		Fulfill(cross(cur), 99, digest, testTimestamp, promptDigest, "fixture", "review", "review", 1, matchAnswer)
	})
	expectPanic(t, "invalid digest", func() {
		Fulfill(cross(cur), first, "abcd", testTimestamp, promptDigest, "fixture", "review", "review", 1, matchAnswer)
	})
	expectPanic(t, "digest count does not match sources", func() {
		Fulfill(cross(cur), first, digest+","+digest2, testTimestamp, promptDigest, "fixture", "review", "review", 1, matchAnswer)
	})
	expectPanic(t, "invalid citation count", func() {
		Fulfill(cross(cur), first, digest, testTimestamp, promptDigest, "fixture", "review", "review", 0, matchAnswer)
	})

	Fulfill(cross(cur), first, digest, testTimestamp, promptDigest, "fixture", "review", "review", 1, matchAnswer)
	rendered = Render(strconv.Itoa(first))
	expectContains(t, rendered, "state=fulfilled")
	expectContains(t, rendered, "accepted=1")
	expectContains(t, rendered, "citation_count=1")
	expectContains(t, rendered, "source_sha256_1="+digest)
	if accepted != 1 {
		t.Fatal("expected one accepted job")
	}

	expectPanic(t, "request is not pending", func() {
		Fulfill(cross(cur), first, digest, testTimestamp, promptDigest, "fixture", "review", "review", 1, matchAnswer)
	})

	testing.SetRealm(testing.NewUserRealm(requester))
	late := Request(cross(cur), "", m45, fulfiller.String(), 1)
	testing.SkipHeights(2)
	testing.SetRealm(testing.NewUserRealm(fulfiller))
	expectPanic(t, "deadline passed", func() {
		Fulfill(cross(cur), late, digest, testTimestamp, promptDigest, "fixture", "review", "review", 1, matchAnswer)
	})

	testing.SetRealm(testing.NewUserRealm(other))
	Expire(cross(cur), late)
	expectContains(t, Render(strconv.Itoa(late)), "state=expired")
	testing.SetRealm(testing.NewUserRealm(fulfiller))
	expectPanic(t, "request is not pending", func() {
		Fulfill(cross(cur), late, digest, testTimestamp, promptDigest, "fixture", "review", "review", 1, matchAnswer)
	})

	testing.SetRealm(testing.NewUserRealm(requester))
	cancelable := Request(cross(cur), "", m45, fulfiller.String(), 30)
	testing.SetRealm(testing.NewUserRealm(fulfiller))
	expectPanic(t, "only the requester may cancel", func() {
		Cancel(cross(cur), cancelable)
	})
	testing.SetRealm(testing.NewUserRealm(requester))
	Cancel(cross(cur), cancelable)
	expectContains(t, Render(strconv.Itoa(cancelable)), "state=canceled")
	testing.SetRealm(testing.NewUserRealm(fulfiller))
	expectPanic(t, "request is not pending", func() {
		Fulfill(cross(cur), cancelable, digest, testTimestamp, promptDigest, "fixture", "review", "review", 1, matchAnswer)
	})

	testing.SetRealm(testing.NewUserRealm(requester))
	disagreeing := Request(cross(cur), "", m45, fulfiller.String(), 30)
	testing.SetRealm(testing.NewUserRealm(fulfiller))
	expectPanic(t, "invalid source timestamp", func() {
		Fulfill(cross(cur), disagreeing, digest, "123", promptDigest, "fixture", "review", "review", 1, matchAnswer)
	})
	expectPanic(t, "invalid decision", func() {
		Fulfill(cross(cur), disagreeing, digest, testTimestamp, promptDigest, "fixture", "maybe", "review", 1, matchAnswer)
	})
	expectPanic(t, "invalid source mode", func() {
		Fulfill(cross(cur), disagreeing, digest, testTimestamp, promptDigest, "production", "review", "review", 1, matchAnswer)
	})
	expectPanic(t, "invalid answer encoding", func() {
		Fulfill(cross(cur), disagreeing, digest, testTimestamp, promptDigest, "fixture", "review", "review", 1, "abc")
	})
	Fulfill(cross(cur), disagreeing, digest, testTimestamp, promptDigest, "fixture", "review", "no_review", 1, mismatchAnswer)
	rendered = Render(strconv.Itoa(disagreeing))
	expectContains(t, rendered, "state=disputed")
	expectContains(t, rendered, "independent=review")
	expectContains(t, rendered, "model_decision=no_review")
	if accepted != 1 {
		t.Fatal("a disagreement must not increment accepted")
	}

	testing.SetRealm(testing.NewUserRealm(requester))
	agreeing := Request(cross(cur), "", m45, fulfiller.String(), 30)
	testing.SetRealm(testing.NewUserRealm(fulfiller))
	Fulfill(cross(cur), agreeing, digest, testTimestamp, promptDigest, "fixture", "review", "review", 1, matchAnswer)
	expectContains(t, Render(strconv.Itoa(agreeing)), "state=fulfilled")
	if accepted != 2 {
		t.Fatal("expected two accepted jobs")
	}

	consumerPath := "gno.land/r/realm-ai-lab/test/consumer"
	consumer := chain.PackageAddress(consumerPath)

	testing.SetRealm(testing.NewCodeRealm(consumerPath))
	expectPanic(t, "caller must be the transaction signer", func() {
		Request(cross(cur), "", m45, fulfiller.String(), 30)
	})

	testing.SetRealm(testing.NewUserRealm(requester))
	expectPanic(t, "caller must be a realm", func() {
		RequestFromRealm(cross(cur), "", m45, fulfiller.String(), 30)
	})

	testing.SetRealm(testing.NewCodeRealm(consumerPath))
	realmJob := RequestFromRealm(cross(cur), "", m45+","+m25, fulfiller.String(), 30)
	expectContains(t, Render(strconv.Itoa(realmJob)), "requester="+consumer.String())
	expectContains(t, Render(strconv.Itoa(realmJob)), "requester_kind=realm")
	expectContains(t, Render(strconv.Itoa(realmJob)), "source_count=2")
	expectContains(t, Render(strconv.Itoa(agreeing)), "requester_kind=user")
	pendingStatus := Status(cross(cur), realmJob)
	if pendingStatus.State != "pending" {
		t.Fatal("expected pending status for the realm job")
	}
	if pendingStatus.SourceDigest != "" {
		t.Fatal("an unfilled job must not report a source digest")
	}

	testing.SetRealm(testing.NewUserRealm(fulfiller))
	Fulfill(cross(cur), realmJob, digest+","+digest2, testTimestamp, promptDigest, "fixture", "review", "review", 2, matchAnswer)
	testing.SetRealm(testing.NewCodeRealm(consumerPath))
	final := Status(cross(cur), realmJob)
	if final.State != "fulfilled" || final.Citations != 2 || final.Independent != "review" {
		t.Fatal("unexpected realm job status after fulfillment")
	}
	if final.SourceDigest != digest {
		t.Fatal("expected the status read to report the first source digest")
	}

	if Render("99") != "not found" {
		t.Fatal("expected not found for an unknown id")
	}
	if Render("") != Render(strconv.Itoa(realmJob)) {
		t.Fatal("empty render should show the latest job")
	}
}
