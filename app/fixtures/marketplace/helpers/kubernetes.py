# needs: common
import re
import yaml

WORKLOADS = {"Deployment", "StatefulSet", "DaemonSet", "ReplicaSet", "Job", "CronJob", "Pod", "Rollout"}
LIKELY = ("k8s", "kube", "manifest", "deploy", "chart", "helm", "base", "overlay", "gitops", "argo", "cluster", "infra")
NEVER = (".github/", ".gitlab", ".circleci/", "docker-compose", "compose.y", "values", "chart.y", "openapi", "swagger",
         "mkdocs", "locales/", "i18n/", "pnpm-lock", ".pre-commit", "test/", "tests/", "testdata/", "crds/", "crd/")
# Stands for anything Helm fills in, so a check can tell "missing" from "templated".
TEMPLATED = "HELM_TEMPLATED"


def _plain(text):
    """A Helm template as YAML: control lines dropped, values replaced."""
    if "{{" not in text:
        return text
    text = re.sub(r"\{\{-?\s*/\*.*?\*/\s*-?\}\}", "", text, flags=re.S)
    lines = []
    for line in text.split("\n"):
        bare = line.strip()
        if bare.startswith("{{") and bare.endswith("}}") and bare.count("{{") == 1:
            if re.match(r"\{\{-?\s*(toYaml|include|tpl|template|with|\.)", bare) and not re.match(r"\{\{-?\s*with", bare):
                indent = re.search(r"n?indent\s+(\d+)", bare)
                width = int(indent.group(1)) if indent else len(line) - len(line.lstrip())
                lines.append(" " * width + f"{TEMPLATED}{len(lines)}: true")
            else:
                lines.append("")
            continue
        lines.append(re.sub(r"\{\{.*?\}\}", TEMPLATED, line))
    return "\n".join(lines)


def templated(value):
    """Is this value, or part of it, filled in by Helm?"""
    if isinstance(value, dict):
        return any(str(k).startswith(TEMPLATED) for k in value)
    return TEMPLATED in str(value)


def manifests(project):
    """Every Kubernetes object in the project, as [(path, object)]."""
    paths = [
        p for p in find(own_files(project.list_files()), "*.yaml", "*.yml", "*.yaml.tpl")
        if not any(n in "/" + p.lower() for n in NEVER)
    ]
    paths.sort(key=lambda p: (not any(h in p.lower() for h in LIKELY), p))
    objects = []
    for path, text in read_all(project.get_file_content, paths, limit=120).items():
        if "apiVersion" not in text or "kind" not in text:
            continue
        for part in re.split(r"^---.*$", _plain(text), flags=re.M):
            try:
                doc = yaml.safe_load(part)
            except yaml.YAMLError:
                continue
            docs = doc.get("items") or [] if isinstance(doc, dict) and doc.get("kind") == "List" else [doc]
            objects += [(path, d) for d in docs if isinstance(d, dict) and d.get("apiVersion") and d.get("kind")]
    return objects


def named(path, obj):
    """"path: Kind/name", how problems point at an object."""
    about = obj.get("metadata") if isinstance(obj.get("metadata"), dict) else {}
    name = str(about.get("name") or f"{about.get('generateName', '?')}*")
    return f"{path}: {obj['kind']}/{readable(name)}"


def readable(text):
    """A name or a value as people know it, where Helm fills in a part."""
    return re.sub(TEMPLATED + r"\d*", "<from values>", str(text))


def of_kind(objects, *kinds):
    return [(p, o) for p, o in objects if o["kind"] in kinds]


def pod_of(obj):
    """The pod spec inside a workload, or None for a partial (a patch)."""
    steps = {"Pod": ("spec",), "CronJob": ("spec", "jobTemplate", "spec", "template", "spec")}.get(obj["kind"], ("spec", "template", "spec"))
    spec = obj
    for step in steps:
        # Helm may fill in a whole part: then there is nothing to read.
        spec = spec.get(step) if isinstance(spec, dict) else None
    return spec if isinstance(spec, dict) and spec.get("containers") else None


def workloads(objects):
    """[(where, workload, pod spec)] for everything that runs pods."""
    found = []
    for path, obj in objects:
        if obj["kind"] in WORKLOADS and isinstance(obj.get("spec"), dict):
            pod = pod_of(obj)
            if pod:
                found.append((named(path, obj), obj, pod))
    return found


def containers_of(pod, init=True):
    """A pod's containers. One without an image is a Kustomize patch of a
    container defined elsewhere, and is left out."""
    both = [pod.get("containers"), pod.get("initContainers") if init else None]
    return [c for group in both if isinstance(group, list) for c in group if isinstance(c, dict) and c.get("image")]


def check_containers(project, problem, passed, failed, init=True, kinds=WORKLOADS):
    """Runs ``problem(container, pod, workload)`` over every container; it
    returns what is wrong, or None."""
    running = [w for w in workloads(manifests(project)) if w[1]["kind"] in kinds]
    if not running:
        return not_applicable("no Kubernetes workloads")
    problems, checked = [], 0
    for where, obj, pod in running:
        for container in containers_of(pod, init):
            checked += 1
            wrong = problem(container, pod, obj)
            if wrong:
                problems.append(f"{where}, container {readable(container.get('name', '?'))}: {readable(wrong)}")
    return verdict(problems, checked, passed, failed)


def check_pods(project, problem, passed, failed, kinds=WORKLOADS):
    """The same, once per pod: ``problem(pod, workload)``."""
    running = [w for w in workloads(manifests(project)) if w[1]["kind"] in kinds]
    if not running:
        return not_applicable("no Kubernetes workloads of this kind")
    problems = [f"{where}: {readable(wrong)}" for where, obj, pod in running if (wrong := problem(pod, obj))]
    return verdict(problems, len(running), passed, failed)


def security(container, pod, key):
    """A securityContext setting, the container's over the pod's; TEMPLATED
    when Helm fills it in, None when it isn't set."""
    own, shared = container.get("securityContext") or {}, pod.get("securityContext") or {}
    for context in (own, shared):
        if isinstance(context, dict) and key in context:
            return context[key]
    return TEMPLATED if templated(own) or templated(shared) else None
