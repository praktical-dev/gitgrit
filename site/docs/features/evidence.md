---
description: "See why a standard passed or failed: the exact lines, files and commit behind every result, read back and verified by GitGrit after the run."
---

# Evidence

A result says *what*: "Unpinned base image: golang:latest". **Evidence** says *where*: line 1 of the `Dockerfile`, columns 6 to 19, in that commit. Every piece is read back from the repository by GitGrit itself, so you can trust a result, or fix it, without repeating the search.

<video class="gg-video" controls muted playsinline preload="metadata" poster="../../images/app/evidence-run.jpg" aria-label="A failed standard's evidence: the quoted line, the line in its file, the files searched for a missing CODEOWNERS, and the project's compliance report">
  <source src="../../videos/evidence.webm" type="video/webm">
</video>

## On a result

Open any result from a project's **Results** tab. Its evidence comes first:

![A failed run and its evidence: the quoted line with the unpinned image marked](../images/app/evidence-run.jpg){ .gg-shot loading=lazy }

Each piece says whether it shows the standard being met (**Meets**) or broken (**Breach**), and is one of three kinds:

| Kind | What it shows | What you can open |
|---|---|---|
| **Quoted lines** | The lines the result rests on, with the exact text marked | The location opens those lines on GitHub or GitLab. **Show in file** opens the file in GitGrit with the lines marked |
| **File present** | A file that is there, such as a `LICENSE` | The path opens the file |
| **File absent** | A file that isn't, such as a missing `CODEOWNERS` | **Show the files** lists the files GitGrit looked through |

Links point at the commit the run read, so they keep showing the same code after later pushes. For an [artifact project](../getting-started/artifact-projects.md), files open in GitGrit, from the build you uploaded.

![Show in file: the Dockerfile with the unpinned image marked](../images/app/evidence-in-file.jpg){ .gg-shot loading=lazy }

"No such file" is easy to claim and hard to check, so GitGrit keeps the list it searched:

![The files GitGrit looked through for a CODEOWNERS file](../images/app/evidence-files.jpg){ .gg-shot loading=lazy }

## Verified by GitGrit

A standard is code, and some standards ask an AI model. Neither is taken at its word. After the run, outside the sandbox, GitGrit reads each cited location again at the same commit:

| Status | Meaning |
|---|---|
| **Verified** | The location says what the evidence claims |
| **Mismatch** | It says something else. You see what was cited and what is really there |
| **Unverifiable** | The location couldn't be read back: the platform didn't answer, or the repository is too large for the platform to list every file |

The result sums them up, such as **Evidence verified · 3/3**. One mismatch is enough to make it **Evidence contradicted**, and a [report](reports.md) then doesn't count the standard as met, even if the run passed. A mismatch never changes the standard's result or the project's score.

**No evidence** means the standard recorded none. The result is still valid: nothing was cited to check.

## Get evidence from your standards

- **[Marketplace](marketplace.md) standards** record evidence. If you installed one before evidence existed, update it on the Marketplace page. Results from before the update stay without evidence.
- **[AI standards](ai.md)** cite the lines their verdict rests on. You don't need to change anything.
- **Your own standards** record evidence with the `evidence` parameter: see [Writing Standards](../getting-started/standards.md#evidence).

## What GitGrit stores

Evidence is stored for one reason: to show it to the members of your workspace. It covers only what your standards check:

- the quoted lines, with up to six lines on each side
- the file's path, the commit and a hash of the file
- for a missing file, the names of the files that were searched

GitGrit keeps no other copy of your repositories' files. Evidence is deleted with its result; a [saved report copy](reports.md#save-a-copy) keeps its own. See the [Privacy Policy](../legal/privacy.md).

!!! warning "Secrets"
    Evidence can quote a file that holds a secret, and the members of your workspace can see it. Treat any secret a standard finds as leaked: revoke it, then remove it from the repository.
