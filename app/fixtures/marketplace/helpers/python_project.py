# needs: common
import re
import tomllib


def pyprojects(project):
    """Every pyproject.toml as [(path, parsed)], the root's first."""
    paths = sorted(find(own_files(project.list_files()), "pyproject.toml"), key=lambda p: (p.count("/"), p))
    out = []
    for path, text in read_all(project.get_file_content, paths, limit=20).items():
        try:
            out.append((path, tomllib.loads(text)))
        except tomllib.TOMLDecodeError:
            continue
    return out


def _named(requirement):
    found = re.match(r"\s*([A-Za-z0-9][\w.-]*)\s*(?:\[[^\]]*\])?\s*(.*)", str(requirement))
    return (re.sub(r"[-_.]+", "-", found.group(1)).lower(), found.group(2).split(";")[0].split("#")[0].strip()) if found else ("", "")


def python_dependencies(project):
    """{package: version rule} from pyproject.toml, requirements files,
    Pipfile and setup.cfg, development groups included."""
    out = {}
    for _, doc in pyprojects(project):
        meta = doc.get("project") or {}
        groups = [meta.get("dependencies") or [], *(meta.get("optional-dependencies") or {}).values(),
                  *(doc.get("dependency-groups") or {}).values()]
        out.update(_named(r) for group in groups for r in group if isinstance(r, str))
        poetry = (doc.get("tool") or {}).get("poetry") or {}
        tables = [poetry.get("dependencies") or {}, poetry.get("dev-dependencies") or {},
                  *((g or {}).get("dependencies") or {} for g in (poetry.get("group") or {}).values())]
        for table in tables:
            for name, rule in table.items():
                out[_named(name)[0]] = str(rule.get("version", "") if isinstance(rule, dict) else rule)
    paths = find(own_files(project.list_files()), "requirements*.txt", "requirements*.in", "*/requirements/*.txt", "*/requirements/*.in", "pipfile", "setup.cfg", "setup.py")
    for path, text in read_all(project.get_file_content, paths, limit=20).items():
        if path.lower().endswith((".txt", ".in")):
            out.update(_named(line) for line in text.split("\n") if line.strip() and not line.strip().startswith(("#", "-")))
        elif path.lower().endswith("pipfile"):
            out.update(_named(line.replace("=", " ", 1).replace('"', "")) for line in text.split("\n") if re.match(r"[\w.-]+\s*=", line))
        else:
            out.update(_named(r) for r in re.findall(r"^\s*[\"']?([A-Za-z0-9][\w.-]*(?:\[[^\]]*\])?\s*[<>=~!]=?[^\"'\n]*)", text, re.M))
    out.pop("", None)
    return out
