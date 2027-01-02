# needs: common
import re

CI_FILES = (
    ".github/workflows/*.yml", ".github/workflows/*.yaml", ".github/actions/*/action.yml",
    ".github/actions/*/action.yaml", ".gitlab-ci.yml", ".gitlab/*.yml", ".gitlab-ci/*.yml",
    ".circleci/*.yml", "azure-pipelines*.yml", ".azure-pipelines/*.yml", "bitbucket-pipelines.yml",
    "jenkinsfile*", ".buildkite/*.yml", ".buildkite/*.yaml", ".drone.yml", ".travis.yml",
    "cloudbuild.yaml", "cloudbuild.yml", "buildspec*.yml", ".woodpecker*.yml", ".tekton/*.yaml",
)
# What a pipeline usually calls instead of spelling the tool out.
TASK_FILES = (
    "makefile", "taskfile.yml", "taskfile.yaml", "justfile", "package.json", "tox.ini",
    "noxfile.py", ".pre-commit-config.yaml", "lefthook.yml", "magefile.go", "pyproject.toml",
)


def ci_files(project):
    """The pipeline files, as {path: text}: always the whole repository's,
    because a monorepo's pipelines live at its root."""
    found = find(project.list_repository_files(), *CI_FILES)
    return read_all(project.get_repository_file_content, found, limit=60)


def without_comments(text):
    """Blank out lines that are only a comment; line numbers stay right."""
    return "\n".join("" if re.match(r"\s*(#|//)", line) else line for line in text.split("\n"))


def mentions(texts, *patterns):
    """Where any pattern appears outside comments, as "path:line"."""
    rule = re.compile("|".join(f"(?:{p})" for p in patterns), re.I)
    found = []
    for path, text in texts.items():
        for number, line in enumerate(without_comments(text).split("\n"), 1):
            if rule.search(line):
                found.append(f"{path}:{number}")
    return found


def pipeline_runs(project, *patterns):
    """(has a pipeline, where it runs something matching). Looks in the
    pipeline files first, then in the task files they call."""
    pipelines = ci_files(project)
    if not pipelines:
        return False, []
    found = mentions(pipelines, *patterns)
    if not found:
        tasks = find(own_files(project.list_files()), *TASK_FILES)
        found = mentions(read_all(project.get_file_content, tasks, limit=20), *patterns)
    return True, found


def require_in_pipeline(project, what, patterns, hint=""):
    """Passes when the pipeline runs one of the tools."""
    exists, found = pipeline_runs(project, *patterns)
    if not exists:
        return lacking(f"No CI pipeline, so nothing runs {what}")
    if not found:
        # The pipeline is there to read: its files are the evidence.
        return outcome(False, 0, f"CI doesn't run {what}." + (f" {hint}" if hint else ""))
    return require(found, f"CI runs {what}", "")
