package inference

func Score(x [8]int64) int64 {
	w := [8]int64{1024, -512, 256, 0, 0, 0, 0, 0}
	score := int64(-256) * 1024
	for i := 0; i < len(x); i++ {
		if x[i] < -8192 || x[i] > 8192 {
			panic("input out of range")
		}
		score += w[i] * x[i]
	}
	return score
}

func Classify(x [8]int64) bool {
	return Score(x) >= 0
}
