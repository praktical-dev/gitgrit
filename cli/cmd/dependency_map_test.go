package cmd

import (
	"bytes"
	"strings"
	"testing"
	"time"

	"github.com/kfirzvi-com/gitgrit/cli/internal/api"
)

func TestPrintDependencyMap(t *testing.T) {
	at := time.Date(2026, 12, 20, 3, 0, 0, 0, time.Local)
	m := &api.DependencyMap{
		Enabled: false, Schedule: "0 3 * * *", TimeZone: "UTC", ModelLabel: "Reasoning role (not set up)",
		Projects: []api.ProjectGuess{{Project: "ledger-api", Commit: "c0ffee1234", GuessedAt: &at, Status: "ok"}},
	}
	var out bytes.Buffer
	printDependencyMap(&out, m)
	for _, want := range []string{"off: nothing guesses", "0 3 * * * (UTC)", "ledger-api", "c0ffee1", "20 Dec 03:00", "Next:     -"} {
		if !strings.Contains(out.String(), want) {
			t.Errorf("missing %q in:\n%s", want, out.String())
		}
	}
}
