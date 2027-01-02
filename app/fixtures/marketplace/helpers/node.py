# needs: common
import json


def packages(project):
    """Every package.json that is ours, as [(path, parsed)], the root's first."""
    paths = sorted(own_manifests(project.list_files(), "package.json"), key=lambda p: (p.count("/"), p))
    out = []
    for path, text in read_all(project.get_file_content, paths, limit=40).items():
        try:
            doc = json.loads(text)
        except ValueError:
            continue
        if isinstance(doc, dict):
            out.append((path, doc))
    return out


def dependencies(pkg, *groups):
    """{name: version} from the given groups (default: dependencies and devDependencies)."""
    out = {}
    for group in groups or ("dependencies", "devDependencies"):
        if isinstance(pkg.get(group), dict):
            out.update({k: str(v) for k, v in pkg[group].items()})
    return out


def every_dependency(pkgs, *groups):
    return {name for _, pkg in pkgs for name in dependencies(pkg, *groups)}


def read_json_with_comments(text):
    """tsconfig-style JSON: comments and trailing commas allowed."""
    out, i, quoted = [], 0, False
    while i < len(text):
        two = text[i:i + 2]
        if quoted:
            if text[i] == "\\":
                out.append(two)
                i += 2
                continue
            quoted = text[i] != '"'
        elif text[i] == '"':
            quoted = True
        elif two == "//":
            i = text.find("\n", i)
            if i < 0:
                break
        elif two == "/*":
            i = text.find("*/", i) + 2
            if i < 2:
                break
            continue
        elif text[i] == "," and text[i + 1:].lstrip()[:1] in ("}", "]"):
            i += 1
            continue
        out.append(text[i])
        i += 1
    try:
        return json.loads("".join(out))
    except ValueError:
        return None
