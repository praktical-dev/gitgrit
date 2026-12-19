package cmd

import (
	"fmt"
	"io"
	"time"

	"github.com/spf13/cobra"

	"github.com/kfirzvi-com/gitgrit/cli/internal/api"
	"github.com/kfirzvi-com/gitgrit/cli/internal/output"
)

func newDependencyMapCmd() *cobra.Command {
	c := &cobra.Command{
		Use:     "dependency-map",
		Aliases: []string{"map"},
		Short:   "When an LLM guesses each project's dependencies again, and with which model",
		Long: "An LLM reads each project's repository to guess what it depends on. It runs on the\n" +
			"workspace's schedule, and only for projects whose default branch has a new commit\n" +
			"since their last guess. Pushes and new projects wait for it, or for `guess-now`.",
	}
	c.AddCommand(dependencyMapShow(), dependencyMapSet(), dependencyMapGuessNow())
	return c
}

func dependencyMapShow() *cobra.Command {
	return &cobra.Command{
		Use:   "show",
		Short: "The setting, then each project's last guess",
		Args:  cobra.NoArgs,
		RunE: func(cmd *cobra.Command, args []string) error {
			t, err := resolve(cmd.Context(), "", false)
			if err != nil {
				return err
			}
			resp, err := t.s.API.GetDependencyMapSettingWithResponse(cmd.Context(), t.ws.ID)
			if err != nil {
				return err
			}
			if err := checkResp(resp.HTTPResponse, resp.Body); err != nil {
				return err
			}
			return emit(cmd.OutOrStdout(), resp.Body, func() { printDependencyMap(cmd.OutOrStdout(), resp.JSON200) })
		},
	}
}

func dependencyMapSet() *cobra.Command {
	var on, off bool
	var schedule, zone, model string
	cmd := &cobra.Command{
		Use:   "set",
		Short: "Turn guessing on or off, change its schedule, time zone or model (owners and admins)",
		Example: "  gitgrit dependency-map set --schedule weekly --time-zone Europe/Madrid\n" +
			"  gitgrit dependency-map set --schedule '30 5 * * 1-5' --model role:code\n" +
			"  gitgrit dependency-map set --off",
		Args: cobra.NoArgs,
		RunE: func(cmd *cobra.Command, args []string) error {
			if on && off {
				return fmt.Errorf("pick --on or --off, not both")
			}
			body := api.PatchedDependencyMapUpdateRequest{}
			if on || off {
				body.Enabled = &on
			}
			if cmd.Flags().Changed("schedule") {
				body.Schedule = &schedule
			}
			if cmd.Flags().Changed("time-zone") {
				body.TimeZone = &zone
			}
			if cmd.Flags().Changed("model") {
				body.Model = &model
			}
			t, err := resolve(cmd.Context(), "", false)
			if err != nil {
				return err
			}
			resp, err := t.s.API.UpdateDependencyMapSettingWithResponse(cmd.Context(), t.ws.ID, body)
			if err != nil {
				return err
			}
			if err := checkResp(resp.HTTPResponse, resp.Body); err != nil {
				return err
			}
			return emit(cmd.OutOrStdout(), resp.Body, func() { printDependencyMap(cmd.OutOrStdout(), resp.JSON200) })
		},
	}
	f := cmd.Flags()
	f.BoolVar(&on, "on", false, "guess on the schedule")
	f.BoolVar(&off, "off", false, "never guess, not even guess-now")
	f.StringVar(&schedule, "schedule", "", "daily, weekly, hourly, or a five-field cron")
	f.StringVar(&zone, "time-zone", "", "the schedule's IANA time zone, e.g. Europe/Madrid")
	f.StringVar(&model, "model", "", "role:reasoning, role:code, or model:<provider id>:<model>")
	return cmd
}

func dependencyMapGuessNow() *cobra.Command {
	return &cobra.Command{
		Use:   "guess-now",
		Short: "Guess every project again now, changed or not: one LLM run each (owners and admins)",
		Args:  cobra.NoArgs,
		RunE: func(cmd *cobra.Command, args []string) error {
			t, err := resolve(cmd.Context(), "", false)
			if err != nil {
				return err
			}
			resp, err := t.s.API.GuessDependencyMapNowWithResponse(cmd.Context(), t.ws.ID)
			if err != nil {
				return err
			}
			if err := checkResp(resp.HTTPResponse, resp.Body); err != nil {
				return err
			}
			return emit(cmd.OutOrStdout(), resp.Body, func() {
				fmt.Fprintf(cmd.OutOrStdout(), "Guessing %d project(s) again. Each updates as it finishes.\n", resp.JSON202.Queued)
			})
		},
	}
}

func printDependencyMap(w io.Writer, m *api.DependencyMap) {
	state := "on"
	if !m.Enabled {
		state = "off: nothing guesses"
	}
	fmt.Fprintf(w, "Guessing: %s\nSchedule: %s (%s)\nModel:    %s\nNext:     %s\n\n",
		state, m.Schedule, m.TimeZone, m.ModelLabel, stamp(m.NextRunAt))
	tb := output.NewTable(w, "PROJECT", "GUESSED", "COMMIT", "MODEL", "STATUS")
	for _, g := range m.Projects {
		tb.Row(g.Project, stamp(g.GuessedAt), dash(short(g.Commit)), dash(g.Model), string(g.Status))
	}
	tb.Flush()
}

// stamp is a time in the reader's zone, or "-" when there is none.
func stamp(at *time.Time) string {
	if at == nil {
		return "-"
	}
	return at.Local().Format("2 Jan 15:04")
}

func short(sha string) string {
	if len(sha) > 7 {
		return sha[:7]
	}
	return sha
}
