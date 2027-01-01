package cmd

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"strings"
	"time"

	"github.com/spf13/cobra"

	"github.com/kfirzvi-com/gitgrit/cli/internal/api"
	"github.com/kfirzvi-com/gitgrit/cli/internal/gitctx"
)

// pollEvery is how often `check --wait` asks for results.
var pollEvery = 3 * time.Second

func newCheckCmd() *cobra.Command {
	var project, branch, sha string
	var wait bool
	var timeout time.Duration
	var failUnder int
	cmd := &cobra.Command{
		Use:   "check",
		Short: "Check a commit against the project's standards",
		Long: `Make sure a commit is checked against the standards that apply to its
branch: one commit (--sha) or the branch's latest. When the commit already
has a check on the branch (its push or pull request started one), that
check is followed instead of running the standards again; a check that ended
with no score runs again. With --wait, wait for the verdict and exit by it.

In CI, always pass the project, the branch and the commit you built. In
GitHub Actions:

  pull_request:  --branch "${{ github.head_ref }}"
                 --sha "${{ github.event.pull_request.head.sha }}"
  push:          --branch "$GITHUB_REF_NAME" --sha "$GITHUB_SHA"
  tag push:      --branch "${{ github.event.repository.default_branch }}"
                 --sha "$GITHUB_SHA"

  gitgrit check --project "$GITHUB_REPOSITORY" --branch "$BRANCH" --sha "$SHA" --wait

(--project names the repository, so no checkout is needed. On a pull request
$GITHUB_SHA is GitHub's merge commit, which GitGrit never checks.)

Exit codes with --wait:
  0  the commit is scored and passes
  1  the commit failed: every standard ran and a Required one failed (it
     reads F and has no score), or the score is under --fail-under
  2  no score: an expected standard errored or never ran on the commit
     (the reason says which), nothing ran or will run (no standard applies
     to the branch, or the workspace's runs are paused), or --timeout
     passed while still checking

Inside a git repository the branch defaults to the checked-out one.`,
		Args: cobra.NoArgs,
		RunE: func(cmd *cobra.Command, args []string) error {
			ctx := cmd.Context()
			t, err := resolve(ctx, project, true)
			if err != nil {
				return err
			}
			if branch == "" && project == "" {
				branch = gitctx.CurrentBranch()
			}
			body := api.RunCheckRequest{}
			if branch != "" {
				body.Branch = &branch
			}
			if sha != "" {
				full := gitctx.FullSHA(sha)
				body.Sha = &full
			}
			resp, err := t.s.API.RunProjectCheckWithResponse(ctx, t.ws.ID, t.p.ID, body)
			if err != nil {
				return err
			}
			if err := checkResp(resp.HTTPResponse, resp.Body); err != nil {
				return err
			}
			run := resp.JSON202
			if !wait {
				return emit(cmd.OutOrStdout(), resp.Body, func() { fmt.Fprintln(cmd.OutOrStdout(), run.Message) })
			}
			if !jsonFlag {
				fmt.Fprintln(cmd.ErrOrStderr(), run.Message)
				if sha == "" {
					fmt.Fprintln(cmd.ErrOrStderr(), "Tip: pass --sha with the commit you built, so the score is for exactly that commit.")
				}
			}
			if why := nothingRuns(run); why != "" {
				// Fail closed: a gate that ran nothing must not pass.
				fmt.Fprintln(cmd.ErrOrStderr(), why)
				return &ExitError{Code: 2}
			}
			ctx, cancel := context.WithTimeout(ctx, timeout)
			defer cancel()
			var commit *api.Commit
			var raw []byte
			if run.CommitSha != nil {
				commit, raw, err = waitForCommit(ctx, t, *run.CommitSha, run.Branch)
			} else {
				commit, raw, err = waitForBranchHead(ctx, t, run.Branch)
			}
			if err != nil {
				if errors.Is(ctx.Err(), context.DeadlineExceeded) {
					fmt.Fprintln(cmd.ErrOrStderr(), err)
					return &ExitError{Code: 2}
				}
				return err
			}
			if err := emit(cmd.OutOrStdout(), raw, func() {
				fmt.Fprintln(cmd.OutOrStdout())
				printCommit(cmd.OutOrStdout(), commit)
			}); err != nil {
				return err
			}
			code, why := verdict(commit, failUnder)
			if why != "" && !jsonFlag {
				fmt.Fprintln(cmd.ErrOrStderr(), why)
			}
			if code != 0 {
				return &ExitError{Code: code}
			}
			return nil
		},
	}
	f := cmd.Flags()
	f.StringVarP(&project, "project", "p", "", "project id or org/repo (default: this repository)")
	f.StringVarP(&branch, "branch", "b", "", "branch (default: the checked-out one, else the project's default)")
	f.StringVar(&sha, "sha", "", "commit to check (default: the branch's latest)")
	f.BoolVar(&wait, "wait", false, "wait for the check; exit by the commit's score (see Exit codes)")
	f.DurationVar(&timeout, "timeout", 15*time.Minute, "how long --wait waits")
	f.IntVar(&failUnder, "fail-under", -1, "with --wait, also fail when the score is under this (0-100)")
	return cmd
}

// nothingRuns says why a check request started nothing and follows nothing
// (the workspace's runs are paused, or no standard applies to the branch),
// or "" when there is a check to wait for. Servers from before reused_check,
// paused and nothing_to_run say it by queueing nothing.
func nothingRuns(run *api.RunCheckResult) string {
	if run.ReusedCheck != nil {
		return ""
	}
	paused := run.Paused != nil && *run.Paused
	nothing := run.NothingToRun != nil && *run.NothingToRun
	if !paused && !nothing && (run.Queued > 0 || run.AlreadyRunning > 0) {
		return ""
	}
	if run.Message != "" {
		return "No score: " + strings.TrimSuffix(run.Message, ".") + "."
	}
	return "No score: nothing ran on the commit."
}

// verdict turns a finished check into the exit code and, when it is not 0,
// a sentence saying why: the commit's one outcome decides.
func verdict(c *api.Commit, failUnder int) (int, string) {
	s := c.CommitScore
	if s == nil {
		return 2, "No score: the commit has no outcome yet."
	}
	if s.Standards.Expected == 0 {
		return 2, "No score: no standard was expected on the commit."
	}
	switch s.Outcome {
	case api.OutcomeEnumChecking:
		return 2, "No score: the commit is still being checked."
	case api.OutcomeEnumNoScore:
		if s.Reason == "" {
			return 2, "No score: not every standard has a result on this commit."
		}
		return 2, "No score: " + s.Reason + "."
	case api.OutcomeEnumFailed:
		// Failed is a verdict, not a number: a failed commit has no value.
		return 1, "Failed: " + s.Reason + "."
	}
	if s.Value == nil {
		return 2, "No score: the commit has no value."
	}
	if failUnder >= 0 && *s.Value < failUnder {
		return 1, fmt.Sprintf("Score %d is under %d.", *s.Value, failUnder)
	}
	return 0, ""
}

// waitForCommit polls the commit, as checked on branch, until none of its runs
// is going: its newest check there gives the verdict, whichever started it.
func waitForCommit(ctx context.Context, t *target, sha, branch string) (*api.Commit, []byte, error) {
	params := &api.GetProjectCommitParams{}
	if branch != "" {
		params.Branch = &branch
	}
	for {
		resp, err := t.s.API.GetProjectCommitWithResponse(ctx, t.ws.ID, t.p.ID, sha, params)
		if err != nil {
			return nil, nil, waitErr(ctx, err)
		}
		switch {
		case resp.StatusCode() == http.StatusNotFound:
			// Not recorded yet: keep waiting.
		case resp.JSON200 != nil && resp.JSON200.Running == 0:
			return resp.JSON200, resp.Body, nil
		default:
			if err := checkResp(resp.HTTPResponse, resp.Body); err != nil {
				return nil, nil, err
			}
		}
		if err := sleep(ctx); err != nil {
			return nil, nil, err
		}
	}
}

// waitForBranchHead covers a check queued before the server could tell which
// commit the branch's head is: the job pins it, so wait for the newest checked
// commit on the branch to finish.
func waitForBranchHead(ctx context.Context, t *target, branch string) (*api.Commit, []byte, error) {
	page := 1
	params := &api.ListProjectCommitsParams{Branch: &branch, Page: &page}
	for {
		resp, err := t.s.API.ListProjectCommitsWithResponse(ctx, t.ws.ID, t.p.ID, params)
		if err != nil {
			return nil, nil, waitErr(ctx, err)
		}
		if err := checkResp(resp.HTTPResponse, resp.Body); err != nil {
			return nil, nil, err
		}
		for _, c := range resp.JSON200.Commits {
			if c.Checked {
				if c.Running == 0 {
					raw, _ := json.Marshal(c)
					return &c, raw, nil
				}
				break
			}
		}
		if err := sleep(ctx); err != nil {
			return nil, nil, err
		}
	}
}

func sleep(ctx context.Context) error {
	select {
	case <-time.After(pollEvery):
		return nil
	case <-ctx.Done():
		return waitErr(ctx, ctx.Err())
	}
}

func waitErr(ctx context.Context, err error) error {
	if errors.Is(ctx.Err(), context.DeadlineExceeded) {
		return errors.New("timed out waiting for the checks; see them later with `gitgrit commits`")
	}
	return err
}
