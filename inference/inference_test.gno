package inference

import "testing"

func TestGoldenScores(t *testing.T) {
	tests := []struct {
		name  string
		input [8]int64
		want  int64
		class bool
	}{
		{"zero", [8]int64{}, -262144, false},
		{"positive", [8]int64{1024}, 786432, true},
		{"threshold", [8]int64{256}, 0, true},
		{"negative weight", [8]int64{0, 1024}, -786432, false},
	}
	for _, test := range tests {
		got := Score(test.input)
		class := Classify(test.input)
		t.Logf("%s score=%d class=%v", test.name, got, class)
		if got != test.want || class != test.class {
			t.Errorf("%s: got (%d, %v), want (%d, %v)", test.name, got, class, test.want, test.class)
		}
	}
}

func TestRejectOutOfRange(t *testing.T) {
	defer func() {
		if recover() == nil {
			t.Error("expected out-of-range input to panic")
		}
	}()
	Score([8]int64{8193})
}
