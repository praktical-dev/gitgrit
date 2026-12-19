package cmd

import (
	"fmt"
	"io"

	"github.com/spf13/cobra"

	"github.com/kfirzvi-com/gitgrit/cli/internal/api"
	"github.com/kfirzvi-com/gitgrit/cli/internal/output"
)

func newRuntimesCmd() *cobra.Command {
	var period, standard, project, ai string
	var limit int
	cmd := &cobra.Command{
		Use:   "runtimes",
		Short: "How long the workspace's standards take to run, and wait in line",
		Long: "The period's standard runs, newest first, then run time and wait by standard, by project,\n" +
			"and AI or not. A run is AI when its standard's evaluate takes llm.\n" +
			"Runs from before these numbers were kept show \"-\": not recorded.",
		Args: cobra.NoArgs,
		RunE: func(cmd *cobra.Command, args []string) error {
			t, err := resolve(cmd.Context(), "", false)
			if err != nil {
				return err
			}
			p := api.GetRuntimesParamsPeriod(period)
			params := &api.GetRuntimesParams{Period: &p, Limit: &limit}
			if standard != "" {
				params.Standard = &standard
			}
			if project != "" {
				params.Project = &project
			}
			if ai != "" {
				a := api.GetRuntimesParamsAi(ai)
				params.Ai = &a
			}
			resp, err := t.s.API.GetRuntimesWithResponse(cmd.Context(), t.ws.ID, params)
			if err != nil {
				return err
			}
			if err := checkResp(resp.HTTPResponse, resp.Body); err != nil {
				return err
			}
			return emit(cmd.OutOrStdout(), resp.Body, func() { printRuntimes(cmd.OutOrStdout(), resp.JSON200) })
		},
	}
	cmd.Flags().StringVar(&period, "period", "7d", "24h, 7d or 30d")
	cmd.Flags().StringVar(&standard, "standard", "", "only this standard, by name")
	cmd.Flags().StringVar(&project, "project", "", "only this project, by id")
	cmd.Flags().StringVar(&ai, "ai", "", "yes, no or unknown (not recorded)")
	cmd.Flags().IntVar(&limit, "limit", 20, "most runs to list")
	return cmd
}

func printRuntimes(w io.Writer, r *api.WorkspaceRuntimes) {
	fmt.Fprintf(w, "Since %s · %d runs\n\n", r.Starts.Format("Jan 2 15:04"), r.RunCount)
	if len(r.Runs) == 0 {
		fmt.Fprintln(w, "No standard runs in this period.")
		return
	}
	tb := output.NewTable(w, "QUEUED", "STANDARD", "PROJECT", "AI", "WAIT", "RUN TIME", "PEAK MEMORY")
	for _, run := range r.Runs {
		tb.Row(run.QueuedAt.Local().Format("Jan 2 15:04"), run.Standard, run.Project, aiWord(run.UsesLlm),
			seconds(run.WaitSeconds), seconds(run.RuntimeSeconds), megabytes(run.PeakMemoryMb))
	}
	tb.Flush()
	fmt.Fprintf(w, "\nRun time: %s · wait: %s\n", spreadText(r.Runtime), spreadText(r.Wait))
	for _, part := range []struct {
		title  string
		groups []api.RuntimeGroup
	}{{"STANDARD", r.ByStandard}, {"PROJECT", r.ByProject}, {"AI", r.ByAi}} {
		fmt.Fprintln(w)
		tb = output.NewTable(w, part.title, "RUNS", "MEDIAN", "P90", "MAX", "TOTAL", "WAIT P90")
		for _, g := range part.groups {
			tb.Row(g.Label, fmt.Sprint(g.Runs), seconds(g.Runtime.Median), seconds(g.Runtime.P90),
				seconds(g.Runtime.Max), seconds(&g.Runtime.Total), seconds(g.Wait.P90))
		}
		tb.Flush()
	}
}

func spreadText(s api.Spread) string {
	if s.Count == 0 {
		return "not recorded"
	}
	return fmt.Sprintf("median %s, p90 %s, longest %s", seconds(s.Median), seconds(s.P90), seconds(s.Max))
}

func aiWord(uses *bool) string {
	switch {
	case uses == nil:
		return "-"
	case *uses:
		return "AI"
	default:
		return "no"
	}
}

// seconds prints a duration the way people read it: 850ms, 2.4s, 3m05s, 1h12m.
func seconds(v *float64) string {
	if v == nil {
		return "-"
	}
	s := *v
	switch {
	case s < 1:
		return fmt.Sprintf("%.0fms", s*1000)
	case s < 60:
		return fmt.Sprintf("%.1fs", s)
	case s < 3600:
		return fmt.Sprintf("%dm%02ds", int(s)/60, int(s)%60)
	default:
		return fmt.Sprintf("%dh%02dm", int(s)/3600, int(s)%3600/60)
	}
}

func megabytes(v *float64) string {
	if v == nil {
		return "-"
	}
	return fmt.Sprintf("%.0f MB", *v)
}
