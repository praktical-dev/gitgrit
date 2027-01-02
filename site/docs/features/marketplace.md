---
description: "Over 200 ready-made engineering standards, by label: security, Kubernetes, Docker, Python, JavaScript, CI/CD and more. Install them in one click and customize them freely."
---

# Standard Marketplace

The marketplace has over 200 ready-made standards. Install the ones you want into your workspace, and change them freely.

## Browsing

Go to **Marketplace** from the navigation bar. Standards are grouped by **label**: a technology such as Docker or Python, or a topic such as security or resilience. Pick one, or search.

![The Standard Marketplace](../images/app/marketplace.jpg){ .gg-shot loading=lazy }

The list filters like every other list in GitGrit, for example `label:docker importance:required`. See [Search and filters](search.md).

Each standard says **why it matters**, **how to fix it** and **where to read more**, and how important we'd make it: Required, Major or Minor. You decide when you attach it.

!!! tip "Start small"
    A project graded against everything at once gets a long list and a low grade. Start with the Required standards of one or two labels, and add more as those pass.

## Installing

Click **Install** on a standard, or select several and click **Install** above the list. This creates a copy in your workspace that you can customize freely. Installing doesn't attach it to any project yet: do that when you add a project, or from the project's **Standards** tab.

Installed standards show a green "Installed" badge in the marketplace.

## Customizing

After installing, the standard is yours to edit — change the code, adjust criteria, modify labels. The original marketplace standard is tracked as a source, so you can see when updates are available.

## Updates

When a marketplace standard is updated (new version), you'll see an "Update available" badge on your standard list and detail pages. Updating overwrites your code with the new version — a confirmation is shown before proceeding.

## They run only where they belong

A standard for Python or Kubernetes runs only on projects that have Python code or use Kubernetes, so you can attach it to all of them. GitGrit reads a project's languages and technologies again on every push.

Some things only show once a standard looks: a rule about Kubernetes deployments has nothing to check in a repository with none. Its result is then **Does not apply**, and it doesn't count toward the grade.

## From the terminal

```sh
gitgrit marketplace list                             # every standard, and what you installed
gitgrit marketplace list --label docker              # one label's
gitgrit marketplace install readme-exists license-file
gitgrit marketplace update license-file              # to the latest version
```

Installed standards are enabled but attached to no project. Attach them with `gitgrit project attach`. See [Command Line](../getting-started/cli.md).
