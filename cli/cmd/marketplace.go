package cmd

import (
	"encoding/json"
	"fmt"
	"io"
	"slices"
	"strings"

	"github.com/spf13/cobra"

	"github.com/kfirzvi-com/gitgrit/cli/internal/api"
	"github.com/kfirzvi-com/gitgrit/cli/internal/output"
)

func newMarketplaceCmd() *cobra.Command {
	c := &cobra.Command{
		Use:     "marketplace",
		Aliases: []string{"market", "mp"},
		Short:   "Browse and install ready-made standards",
	}
	c.AddCommand(marketplaceList(), marketplaceInstall(), marketplaceUpdate())
	return c
}

func installState(s api.MarketplaceStandard) string {
	switch {
	case s.UpdateAvailable:
		return "update available"
	case s.InstalledStandardId != nil:
		return "installed"
	}
	return ""
}

func marketplaceList() *cobra.Command {
	var labels []string
	cmd := &cobra.Command{
		Use:   "list",
		Short: "List ready-made standards, and what this workspace installed",
		Example: "  gitgrit marketplace list --label docker\n" +
			"  gitgrit marketplace list --label python --label security",
		Args: cobra.NoArgs,
		RunE: func(cmd *cobra.Command, args []string) error {
			t, err := resolve(cmd.Context(), "", false)
			if err != nil {
				return err
			}
			resp, err := t.s.API.GetMarketplaceWithResponse(cmd.Context(), t.ws.ID)
			if err != nil {
				return err
			}
			if err := checkResp(resp.HTTPResponse, resp.Body); err != nil {
				return err
			}
			found := withLabels(resp.JSON200.Standards, labels)
			if len(found) == 0 && len(labels) > 0 {
				return fmt.Errorf("no standard has %s; the labels are: %s",
					strings.Join(labels, " and "), strings.Join(labelsOf(resp.JSON200.Standards), ", "))
			}
			body, err := json.Marshal(api.Marketplace{Standards: found})
			if err != nil {
				return err
			}
			return emit(cmd.OutOrStdout(), body, func() {
				w := cmd.OutOrStdout()
				printMarketplaceStandards(w, found)
				fmt.Fprintln(w, "\nInstall some: gitgrit marketplace install <standard>...")
			})
		},
	}
	cmd.Flags().StringArrayVarP(&labels, "label", "l", nil, "only standards with this label (repeat for standards that have them all)")
	return cmd
}

// withLabels keeps the standards that have every one of labels.
func withLabels(standards []api.MarketplaceStandard, labels []string) []api.MarketplaceStandard {
	found := []api.MarketplaceStandard{}
	for _, s := range standards {
		all := true
		for _, l := range labels {
			all = all && slices.Contains(s.Labels, strings.ToLower(l))
		}
		if all {
			found = append(found, s)
		}
	}
	return found
}

// labelsOf lists each label in use once, in order.
func labelsOf(standards []api.MarketplaceStandard) []string {
	var labels []string
	for _, s := range standards {
		labels = append(labels, s.Labels...)
	}
	slices.Sort(labels)
	return slices.Compact(labels)
}

func printMarketplaceStandards(w io.Writer, standards []api.MarketplaceStandard) {
	tb := output.NewTable(w, "STANDARD", "VERSION", "STATE", "DESCRIPTION")
	for _, s := range standards {
		tb.Row(s.Slug, fmt.Sprintf("v%d", s.Version), installState(s), clip(s.Description, 60))
	}
	tb.Flush()
}

func marketplaceInstall() *cobra.Command {
	cmd := &cobra.Command{
		Use:   "install <standard>...",
		Short: "Install ready-made standards into the workspace",
		Long: "Install marketplace standards by slug. Ones the workspace already has are\n" +
			"left as they are. Installed standards are enabled but attached to no\n" +
			"project: attach them with `gitgrit project attach`.",
		Example: "  gitgrit marketplace install readme-exists license-file",
		Args:    cobra.MinimumNArgs(1),
		RunE: func(cmd *cobra.Command, args []string) error {
			t, err := resolve(cmd.Context(), "", false)
			if err != nil {
				return err
			}
			var all []json.RawMessage
			w := cmd.OutOrStdout()
			for _, slug := range args {
				resp, err := t.s.API.InstallMarketplaceStandardWithResponse(cmd.Context(), t.ws.ID, slug)
				if err != nil {
					return err
				}
				if resp.StatusCode() == 404 {
					return fmt.Errorf("no marketplace standard %q; see `gitgrit marketplace list`", slug)
				}
				if err := checkResp(resp.HTTPResponse, resp.Body); err != nil {
					return err
				}
				all = append(all, resp.Body)
				if s := resp.JSON200; !jsonFlag {
					verb := "Installed"
					if !s.Created {
						verb = "Already had"
					}
					fmt.Fprintf(w, "%s %s (%s).\n", verb, s.Name, s.Id)
				}
			}
			body, err := json.Marshal(all)
			if err != nil {
				return err
			}
			if len(all) == 1 {
				body = all[0]
			}
			return emit(w, body, func() {
				fmt.Fprintln(w, "Attach to a project: gitgrit project attach <standard>...")
			})
		},
	}
	// Scripts written when there were packs pass it.
	cmd.Flags().Bool("standard", true, "")
	_ = cmd.Flags().MarkHidden("standard")
	return cmd
}

func marketplaceUpdate() *cobra.Command {
	return &cobra.Command{
		Use:   "update <standard>",
		Short: "Update an installed standard to the marketplace's latest version",
		Args:  cobra.ExactArgs(1),
		RunE: func(cmd *cobra.Command, args []string) error {
			t, err := resolve(cmd.Context(), "", false)
			if err != nil {
				return err
			}
			resp, err := t.s.API.UpdateMarketplaceStandardWithResponse(cmd.Context(), t.ws.ID, args[0])
			if err != nil {
				return err
			}
			if err := checkResp(resp.HTTPResponse, resp.Body); err != nil {
				return err
			}
			return emit(cmd.OutOrStdout(), resp.Body, func() {
				u, w := resp.JSON200, cmd.OutOrStdout()
				fmt.Fprintf(w, "Updated %s to v%d.\n", u.Name, u.Version)
				if u.Runs != nil {
					fmt.Fprintln(w, u.Runs.Message)
				}
			})
		},
	}
}

func clip(s string, n int) string {
	r := []rune(s)
	if len(r) <= n {
		return s
	}
	return string(r[:n-1]) + "…"
}
