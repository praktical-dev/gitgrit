---
description: "Build compliance reports from your standards: pick standards by label and projects by stack, see gaps and verified evidence, go back to any date, save copies and export to PDF."
---

# Compliance Reports

An auditor, a customer or your own leadership asks: *do your repositories meet this?* A **report** answers for a set of standards across a set of projects, with the [evidence](evidence.md) behind every result. Make one for each question you get asked: SOC 2, a customer's security review, your production baseline.

<video class="gg-video" controls muted playsinline preload="metadata" poster="../../images/app/report.jpg" aria-label="Creating a SOC 2 report by label and stack, opening a failed check's evidence, going back to an earlier date and saving a copy">
  <source src="../../videos/reports.webm" type="video/webm">
</video>

## Create a report

Open **Reports** in the top menu and click **New Report**:

![A new SOC 2 report: standards by label, and what the report covers](../images/app/report-form.jpg){ .gg-shot loading=lazy }

1. Name it after what it's for, such as *SOC 2*.
2. Pick the **standards**: by label, one by one, or both. A label such as `soc2` is the easiest: a standard that gets the label later joins the report by itself.
3. Pick the **projects**: every project, or **Choose** to pick by [stack](stacks.md) or one by one. A project added to the stack later joins too.

**This report covers** counts as you pick, and warns you about gaps: a picked standard that isn't attached to a picked project.

## Read a report

![The SOC 2 report: standards met, checks, verified evidence and the grid](../images/app/report.jpg){ .gg-shot loading=lazy }

The top says how many standards are met on **every** project, and how much of the evidence GitGrit [verified](evidence.md#verified-by-gitgrit). The **Overview** has a row per standard and a column per project:

| Mark | Meaning | Counts as a gap |
|---|---|---|
| ✓ | Met | |
| ✗ | Failed | Yes |
| ⚠ | The evidence is contradicted by the files | Yes |
| ! | The run errored | Yes |
| ○ | Not checked: the standard isn't attached to the project, or hasn't run yet | Yes |
| – | Doesn't apply, such as a Node.js standard on a Go project | No |

Click a mark to jump to that result and its evidence:

![A failed check in the report, open at its evidence](../images/app/report-results.jpg){ .gg-shot loading=lazy }

**Needs attention** leaves only the gaps, and **Include evidence** turns the evidence off for a shorter report. Results come from each project's default branch.

## Go back to a date

Set **Results as of** to a past day, and the report shows each standard's latest result at the end of that day, from the results GitGrit already has. Use it for an audit period that has ended, or to see what has changed since.

The standards and projects are the ones the report covers today. Projects added to GitGrit after that day are left out, and the report says so. On the free plan, results go back 14 days.

## Save a copy

**Save a copy** keeps the report exactly as it is on the screen: its date, its filters, its results and its evidence. A copy never changes, whatever happens later to the report, the projects or the standards. Saved copies are listed under the report.

## Share it

- **Print / save PDF** gives the whole report, with the evidence open.
- **Download JSON** gives the same content as data.

Every report ends with a **fingerprint**, a SHA-256 of its content. To check a JSON file against a saved copy in GitGrit, compute the file's own and compare it with the fingerprint on that copy's page:

```bash
jq -jcS 'del(.fingerprint)' report.json | shasum -a 256
```

## One project's report

Every project has a report of its own: click **Compliance report** on the project page. It covers all the standards attached to the project, with the same evidence, PDF and JSON.

!!! note "What a report doesn't cover"
    GitGrit checks what is in your repositories. A SOC 2 audit also asks about work done by people, such as access reviews, policies and training. Those need evidence of their own.
