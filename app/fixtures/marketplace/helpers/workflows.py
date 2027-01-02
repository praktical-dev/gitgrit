# needs: common
import yaml


def workflows(project):
    """GitHub Actions workflows as [(path, text, parsed)]; a file that isn't
    valid YAML has parsed=None."""
    paths = find(project.list_repository_files(), ".github/workflows/*.yml", ".github/workflows/*.yaml")
    out = []
    for path, text in read_all(project.get_repository_file_content, paths, limit=60).items():
        try:
            doc = yaml.safe_load(text)
        except yaml.YAMLError:
            doc = None
        out.append((path, text, doc if isinstance(doc, dict) else None))
    return out


def jobs_of(doc):
    jobs = (doc or {}).get("jobs")
    return [(name, job) for name, job in jobs.items() if isinstance(job, dict)] if isinstance(jobs, dict) else []


def steps_of(job):
    steps = job.get("steps")
    return [s for s in steps if isinstance(s, dict)] if isinstance(steps, list) else []


def triggers_of(doc):
    """The workflow's events as {name: settings}. YAML reads the key `on` as True."""
    on = (doc or {}).get("on", (doc or {}).get(True))
    if isinstance(on, str):
        return {on: {}}
    if isinstance(on, list):
        return {str(e): {} for e in on}
    return {str(k): v or {} for k, v in on.items()} if isinstance(on, dict) else {}
