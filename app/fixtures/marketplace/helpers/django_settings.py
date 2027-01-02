# needs: common
import ast

NOT_PRODUCTION = ("dev", "local", "test", "ci", "debug", "example", "sandbox", "staging")


def django_settings(project):
    """The settings Django runs with in production, as [(path, tree)]: every
    settings module except those named for development, tests or CI."""
    files = own_files(project.list_files())
    if not find(files, "manage.py"):
        return []
    paths = find(files, "settings.py", "*/settings/*.py", "settings_*.py", "*_settings.py", "*/config/settings*.py")
    paths = [p for p in paths if "tests/" not in p and not set(NOT_PRODUCTION) & set(
        p.lower().rsplit("/", 1)[-1].removesuffix(".py").replace("settings", "").strip("_").split("_"))]
    out = []
    for path, text in read_all(project.get_file_content, paths, limit=20).items():
        try:
            out.append((path, ast.parse(text)))
        except (SyntaxError, ValueError):
            continue
    return out


def assigned(settings, name):
    """Every value given to a setting, wherever it is set (inside an `if`
    too), as [("path:line", node)]."""
    out = []
    for path, tree in settings:
        for node in ast.walk(tree):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, (ast.AnnAssign, ast.AugAssign)) else []
            if node.__class__ is ast.AnnAssign and node.value is None:
                continue
            if any(isinstance(t, ast.Name) and t.id == name for t in targets):
                out.append((f"{path}:{node.lineno}", node.value))
    return out


def literal(node):
    """The value when it is written out, else None (it comes from somewhere else)."""
    try:
        return ast.literal_eval(node)
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        return None


def written(settings):
    """All settings code as one string, to look for a name anywhere in it."""
    return "\n".join(ast.unparse(tree) for _, tree in settings)
