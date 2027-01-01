---
description: "See how long your GitGrit standards take to run and wait in line: every run first, then by standard, by project and AI or not."
---

# Run times

**Workspace Settings → Run times** shows how long your standards take, and how long they waited in line before their sandbox started. Every member of the workspace can see it. Open it when runs feel slow.

Pick the **last 24 hours**, **7 days** or **30 days**, and narrow it to one standard, one project, or AI runs only.

The runs come first, newest on top:

| Column | What it is |
|---|---|
| **Queued** | when the push, pull request or manual run asked for it |
| **AI** | whether the standard asks for an LLM (its `evaluate` takes `llm`) |
| **Wait** | from queued to its sandbox starting |
| **Run time** | how long it ran in the sandbox |
| **Peak memory** | the most memory it used, measured inside the sandbox |

Below them, run time over the period, then the **median**, **90th percentile**, **longest** and **total** run time **by standard**, **by project** and **AI or not**.

Runs from before these numbers were kept say *not recorded*: GitGrit does not guess them.

!!! tip "Faster runs"
    A standard that does not ask for an LLM runs without the AI tooling, in a smaller sandbox, and usually takes a few seconds. If a standard is slow, check whether its `evaluate` really needs `llm`.

From the command line: `gitgrit runtimes --period 30d --ai yes`. Over the API: `GET /api/v1/workspaces/{workspace}/runtimes/` (see the [REST API](../api/rest.md)).
