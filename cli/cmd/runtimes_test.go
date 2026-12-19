package cmd

import "testing"

func TestSeconds(t *testing.T) {
	cases := map[float64]string{0.85: "850ms", 2.44: "2.4s", 185: "3m05s", 4320: "1h12m"}
	for in, want := range cases {
		v := in
		if got := seconds(&v); got != want {
			t.Errorf("seconds(%v) = %q; want %q", in, got, want)
		}
	}
	if got := seconds(nil); got != "-" {
		t.Errorf("an unrecorded number prints %q; want -", got)
	}
}

func TestAIWord(t *testing.T) {
	yes, no := true, false
	if aiWord(&yes) != "AI" || aiWord(&no) != "no" || aiWord(nil) != "-" {
		t.Error("aiWord: AI, no, or - when not recorded")
	}
}
