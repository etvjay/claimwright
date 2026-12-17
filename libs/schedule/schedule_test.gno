package schedule

import "testing"

func expectPanic(t *testing.T, want string, fn func()) {
	t.Helper()
	defer func() {
		recovered := recover()
		if recovered == nil {
			t.Fatalf("expected a refusal containing %q, nothing was refused", want)
		}
		message, _ := recovered.(string)
		if !contains(message, want) {
			t.Fatalf("expected %q, got %q", want, message)
		}
	}()
	fn()
}

func contains(haystack, needle string) bool {
	for i := 0; i+len(needle) <= len(haystack); i++ {
		if haystack[i:i+len(needle)] == needle {
			return true
		}
	}
	return len(needle) == 0
}

func TestS1ATransitionNeedsAKeyAndAFutureHeight(t *testing.T) {
	expectPanic(t, "needs a key", func() { New("", 10) })
	expectPanic(t, "due height above zero", func() { New("window-1", 0) })
	expectPanic(t, "due height above zero", func() { New("window-1", -3) })
}

func TestS2StatusFollowsTheHeight(t *testing.T) {
	step := New("window-1", 10)
	if got := step.Status(9); got != NotDue {
		t.Fatalf("at 9 wanted %s, got %s", NotDue, got)
	}
	if got := step.Status(10); got != Due {
		t.Fatalf("at 10 wanted %s, got %s", Due, got)
	}
	if got := step.Fire(11).Status(12); got != Fired {
		t.Fatalf("after firing wanted %s, got %s", Fired, got)
	}
}

func TestS3FireRefusesEarlyAndTwice(t *testing.T) {
	step := New("window-1", 10)
	expectPanic(t, "not due until height 10", func() { step.Fire(9) })
	fired := step.Fire(10)
	expectPanic(t, "already fired at height 10", func() { fired.Fire(11) })
}

func TestS4MissedCountsWindowsInsteadOfSayingTrue(t *testing.T) {
	step := New("window-1", 10)
	if got := step.Missed(9, 5); got != 0 {
		t.Fatalf("before it is due nothing is missed, got %d", got)
	}
	if got := step.Missed(10, 5); got != 1 {
		t.Fatalf("standing in the first window, got %d", got)
	}
	if got := step.Missed(14, 5); got != 1 {
		t.Fatalf("still the first window, got %d", got)
	}
	if got := step.Missed(15, 5); got != 2 {
		t.Fatalf("two windows passed, got %d", got)
	}
	if got := step.Fire(10).Missed(40, 5); got != 0 {
		t.Fatalf("a fired transition has missed nothing, got %d", got)
	}
}

func TestS5TheMessageCarriesTheNumber(t *testing.T) {
	step := New("window-1", 10)
	if got := step.MissedMessage(40, 5); !contains(got, "missed 7 windows since height 10") {
		t.Fatalf("wanted the count and the due height, got %q", got)
	}
	if got := step.MissedMessage(10, 5); got != "missed 1 window since height 10" {
		t.Fatalf("one window is singular, got %q", got)
	}
	if got := step.MissedMessage(9, 5); got != "nothing missed" {
		t.Fatalf("wanted the quiet sentence, got %q", got)
	}
	expectPanic(t, "a window must be a positive number", func() { step.Missed(10, 0) })
}
