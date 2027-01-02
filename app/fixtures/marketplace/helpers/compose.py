# needs: common
import yaml


class _AnyTag(yaml.SafeLoader):
    """Compose files may use tags such as !reset; read them as nothing."""


_AnyTag.add_multi_constructor("!", lambda loader, suffix, node: None)


def compose_services(project):
    """[(path, name, service)] from every Compose file."""
    paths = find(own_files(project.list_files()), "docker-compose*.yml", "docker-compose*.yaml", "compose*.yml", "compose*.yaml")
    out = []
    for path, text in read_all(project.get_file_content, paths, limit=30).items():
        try:
            doc = yaml.load(text, Loader=_AnyTag)
        except yaml.YAMLError:
            continue
        services = doc.get("services") if isinstance(doc, dict) else None
        if isinstance(services, dict):
            out += [(path, name, s) for name, s in services.items() if isinstance(s, dict)]
    return out


def check_services(project, problem, passed, failed):
    """Runs ``problem(name, service)`` over every service; it returns what is
    wrong, or None."""
    found = compose_services(project)
    if not found:
        return not_applicable("no Compose file")
    problems = [f"{path}: {name}: {wrong}" for path, name, s in found if (wrong := problem(name, s))]
    return verdict(problems, len(found), passed, failed)


def environment_of(service):
    """A service's environment as {name: value}, from either way to write it."""
    env = service.get("environment") or {}
    if isinstance(env, list):
        return {str(e).partition("=")[0]: str(e).partition("=")[2] for e in env}
    return {str(k): "" if v is None else str(v) for k, v in env.items()} if isinstance(env, dict) else {}
