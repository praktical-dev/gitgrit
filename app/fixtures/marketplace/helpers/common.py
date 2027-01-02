import fnmatch
from concurrent.futures import ThreadPoolExecutor

NOT_OURS = (
    "node_modules/", "bower_components/", "vendor/", "third_party/", "site-packages/",
    ".venv/", "venv/", ".terraform/", ".git/", "dist/", "build/", "target/", ".next/",
)


def own_files(paths):
    """Without vendored, generated and installed files."""
    return [p for p in paths if not any(("/" + p).find("/" + d) >= 0 for d in NOT_OURS)]


def find(paths, *globs):
    """Paths matching any glob, ignoring case. A glob without a slash matches
    the file name alone; one starting with */ also matches from the root."""
    globs = [g.lower() for g in globs]
    found = []
    for path in paths:
        full = "/" + path.lower()
        name = full.rsplit("/", 1)[-1]
        if any(
            fnmatch.fnmatchcase(name, g) if "/" not in g
            else fnmatch.fnmatchcase(full[1:], g) or fnmatch.fnmatchcase(full, g)
            for g in globs
        ):
            found.append(path)
    return found


def read_all(read, paths, limit=100):
    """Up to ``limit`` files, read in parallel, as {path: text}. Binary and
    missing files are left out; a platform error is raised, never hidden."""
    def one(path):
        try:
            return path, read(path)
        except UnicodeDecodeError:
            return path, None

    with ThreadPoolExecutor(max_workers=12) as pool:
        return {p: text for p, text in pool.map(one, list(paths)[:limit]) if text is not None}


def not_applicable(why):
    return {
        "passed": True,
        "score": 100,
        "message": f"Not applicable: {why}",
        "details": {"applicable": False},
    }


def verdict(problems, checked, passed, failed, **details):
    """Passes when there are no problems. The score is the share of what was
    checked that is fine, and never above 80 while something is wrong."""
    problems = list(dict.fromkeys(problems))
    details["checked"] = checked
    if not problems:
        return {"passed": True, "score": 100, "message": passed, "details": details}
    wrong = min(len(problems), max(checked, 1))
    score = min(80, round(100 * (max(checked, 1) - wrong) / max(checked, 1)))
    details["violations"] = problems[:50]
    if len(problems) > 50:
        details["violations_not_shown"] = len(problems) - 50
    return {
        "passed": False,
        "score": score,
        "message": f"{failed} ({len(problems)} found)",
        "details": details,
    }


def require(evidence, passed, failed, **details):
    """Passes when there is evidence; names the first piece of it."""
    evidence = list(dict.fromkeys(evidence))
    if evidence:
        details["evidence"] = evidence[:20]
        return {"passed": True, "score": 100, "message": f"{passed}: {evidence[0]}", "details": details}
    return {"passed": False, "score": 0, "message": failed, "details": details}


def line_of(text, needle, start=0):
    """The line number ``needle`` first appears on, or 1."""
    at = text.find(needle, start)
    return text.count("\n", 0, at) + 1 if at >= 0 else 1
