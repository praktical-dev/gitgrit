import fnmatch
import re
from concurrent.futures import ThreadPoolExecutor

NOT_OURS = (
    "node_modules/", "bower_components/", "vendor/", "third_party/", "site-packages/",
    ".venv/", "venv/", ".terraform/", ".git/", "dist/", "build/", "target/", ".next/", ".semgrep/",
)
# A project file in here is an input of a test, not how this project is built.
TEST_FOLDERS = ("test/", "tests/", "__tests__/", "spec/", "e2e/", "testdata/", "fixtures/", "__fixtures__/")
CODE = re.compile(r"\.(py|[cm]?[jt]sx?|vue|svelte|go|java|kt|rb|php|cs|rs|scala|sql)$", re.I)

# What this run looked for and didn't find: the evidence when something is missing.
NOT_FOUND = []


def own_files(paths, test_data=False):
    """Without vendored, generated and installed files, and without the files
    tests read (their code stays), unless ``test_data`` is asked for."""
    def inside(path, folders):
        return any("/" + d in "/" + path for d in folders)

    return [p for p in paths if not inside(p, NOT_OURS) and (test_data or CODE.search(p) or not inside(p, TEST_FOLDERS))]


def own_manifests(paths, *globs):
    """The files that say how the project itself is built: not its examples'."""
    return [p for p in find(own_files(paths), *globs) if not re.search(r"(^|/)(examples?|samples?|docs?)/", p, re.I)]


def find(paths, *globs):
    """Paths matching any glob, ignoring case. A glob without a slash matches
    the file name alone; one starting with */ also matches from the root."""
    globs = [g.lower() for g in globs]
    found, matched = [], set()
    for path in paths:
        full = "/" + path.lower()
        name = full.rsplit("/", 1)[-1]
        hits = {
            g for g in globs if (
                fnmatch.fnmatchcase(name, g) if "/" not in g
                else fnmatch.fnmatchcase(full[1:], g) or fnmatch.fnmatchcase(full, g)
            )
        }
        matched |= hits
        if hits:
            found.append(path)
    if len(paths) > 1:  # with one path the question is what kind of file it is
        NOT_FOUND.extend(g for g in globs if g not in matched and g not in NOT_FOUND)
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
    """Nothing here is what the standard is about: no score, either way."""
    message = f"Nothing to check: {why}"
    return {
        "applicable": False,
        "message": message,
        "evidence": [
            {"kind": "missing", "globs": NOT_FOUND[:20], "claim": message},
            {"kind": "read", "claim": message, "fallback": True},
        ],
    }


def verdict(problems, checked, passed, failed, **details):
    """Passes when there are no problems. The score is the share of what was
    checked that is fine, and never above 80 while something is wrong."""
    problems = list(dict.fromkeys(problems))
    details["checked"] = checked
    if not problems:
        return outcome(True, 100, passed, details)
    wrong = min(len(problems), max(checked, 1))
    score = min(80, round(100 * (max(checked, 1) - wrong) / max(checked, 1)))
    details["violations"] = problems[:50]
    if len(problems) > 50:
        details["violations_not_shown"] = len(problems) - 50
    return outcome(False, score, f"{failed} ({len(problems)} found)", details, problems[:50])


def require(evidence, passed, failed, **details):
    """Passes when there is evidence; names the first piece of it."""
    evidence = list(dict.fromkeys(evidence))
    if evidence:
        details["evidence"] = evidence[:20]
        return outcome(True, 100, f"{passed}: {evidence[0]}", details, evidence[:20])
    return lacking(failed, details=details)


def outcome(passed, score, message, details=None, places=()):
    """A result, with the places it names as evidence: "path", "path: what" or
    "path:line: what". When none is a file, those it read are the evidence."""
    cited = [{"kind": "named", "text": str(p), "claim": message} for p in places]
    looked_at = [{"kind": "read", "claim": message, "fallback": True},
                 {"kind": "missing", "globs": NOT_FOUND[:20], "claim": message, "fallback": True}]
    return {"passed": passed, "score": score, "message": message, "details": details or {}, "evidence": cited + looked_at}


def lacking(message, score=0, details=None):
    """A failure because something isn't there: the evidence is what was
    looked for, else what was read."""
    found = outcome(False, score, message, details)
    found["evidence"].insert(0, {"kind": "missing", "globs": NOT_FOUND[:20], "claim": message})
    return found


def unquoted(found):
    """The same result without the lines themselves: they may hold a secret."""
    for item in found.get("evidence", []):
        item["quote"] = False
    return found


def looked_for(*globs):
    """Names what a check finds in its own way, so its absence can be shown."""
    NOT_FOUND[:0] = globs


def line_of(text, needle, start=0):
    """The line number ``needle`` first appears on, or 1."""
    at = text.find(needle, start)
    return text.count("\n", 0, at) + 1 if at >= 0 else 1
