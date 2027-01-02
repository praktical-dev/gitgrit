from __future__ import annotations

import fnmatch
import hashlib
import re

from app.domain.evidence import Source, SourceUnreadable
from app.domain.technologies.detected_technologies import DetectedTechnologies
from app.domain.technologies.technology import Technology


class TechnologyDetector:
    """Finds the technologies in use in a project's files (rule 2). Most show
    in a file's name; Kubernetes, OpenAPI and a Django without a ``manage.py``
    only show inside one, so a limited number of files is opened."""

    NOT_OURS = (
        "node_modules/", "bower_components/", "vendor/", "third_party/", "site-packages/",
        ".venv/", "venv/", ".terraform/", ".git/", "dist/", "build/", "target/", ".next/", ".semgrep/",
    )
    TEST_DATA = ("test/", "tests/", "__tests__/", "spec/", "e2e/", "testdata/", "fixtures/", "__fixtures__/")

    # In the project's own files.
    BY_NAME = {
        Technology.DJANGO: ("manage.py",),
        Technology.DOCKER: ("dockerfile", "dockerfile.*", "*.dockerfile", "containerfile"),
        Technology.COMPOSE: ("docker-compose*.yml", "docker-compose*.yaml", "compose*.yml", "compose*.yaml"),
        Technology.KUBERNETES: ("chart.yaml", "kustomization.yaml", "kustomization.yml"),
        Technology.TERRAFORM: ("*.tf", "*.tofu"),
    }
    # In the whole repository's.
    BY_REPOSITORY_PATH = {
        Technology.GITHUB_ACTIONS: (".github/workflows/*.yml", ".github/workflows/*.yaml"),
        Technology.GITLAB_CI: (".gitlab-ci.yml",),
    }
    NOT_A_DOCKERFILE = (".dockerignore", ".md", ".j2", ".tmpl")

    API_DESCRIPTIONS = (
        "*openapi*.y*ml", "*openapi*.json", "*swagger*.y*ml", "*swagger*.json", "openapi/*.y*ml", "*/openapi/*.y*ml",
        "api.y*ml", "api-spec.y*ml",
    )
    DESCRIBES_AN_API = re.compile(r"^\s*[\"']?(openapi|swagger)[\"']?\s*:", re.M)

    PYTHON_DEPENDENCIES = ("requirements*.txt", "pyproject.toml", "pipfile", "setup.py", "setup.cfg")
    NEEDS_DJANGO = re.compile(r"^\s*[\"']?django[\"']?\s*(\[|[=<>~!;,\"']|$)|[\"']django\s*([\[=<>~!;]|[\"'])", re.M | re.I)

    # Where a Kubernetes object is likely, and YAML that never is one.
    LIKELY = ("k8s", "kube", "manifest", "deploy", "chart", "helm", "base", "overlay", "gitops", "argo", "cluster", "infra")
    NEVER = (
        ".github/", ".gitlab", ".circleci/", "docker-compose", "compose.y", "openapi", "swagger", "mkdocs",
        "locales/", "i18n/", "pnpm-lock", ".pre-commit", "values", "crds/", "crd/",
    )
    OBJECT = re.compile(r"^apiVersion:\s*[\"']?(?!backstage\.io/|skaffold/)\S", re.M)
    OF_A_KIND = re.compile(r"^kind:\s*\S", re.M)

    MAX_MANIFESTS = 120
    MAX_OTHERS = 20

    def __init__(self, project: Source, repository: Source, before: DetectedTechnologies | None = None):
        """``before`` is what the project showed last time."""
        self._project = project
        self._repository = repository
        self._before = before

    def detect(self) -> DetectedTechnologies:
        """Raises ``SourceUnreadable`` when the files can't be listed."""
        files = [p for p in self._project.files() if self._is_own(p)]
        found = {}
        for technology, globs in self.BY_NAME.items():
            matching = [p for p in self._matching(files, globs) if not p.lower().endswith(self.NOT_A_DOCKERFILE)]
            if matching:
                found[technology] = matching[0]
        for technology, globs in self.BY_REPOSITORY_PATH.items():
            if matching := self._matching(self._repository.files(), globs):
                found[technology] = matching[0]
        if Technology.DJANGO not in found:
            self._look_inside(found, Technology.DJANGO, self._matching(files, self.PYTHON_DEPENDENCIES), self._needs_django)
        self._look_inside(found, Technology.OPENAPI, self._matching(files, self.API_DESCRIPTIONS), self._describes_an_api)
        seen = self._look_for_kubernetes(found, files)
        return DetectedTechnologies({t.value: found[t] for t in Technology if t in found}, seen)

    def _look_for_kubernetes(self, found: dict, files: list[str]) -> str:
        manifests = [p for p in self._matching(files, ("*.yaml", "*.yml", "*.yaml.tpl"))
                     if not any(n in "/" + p.lower() for n in self.NEVER)]
        manifests.sort(key=lambda p: (not any(word in p.lower() for word in self.LIKELY), p))
        seen = hashlib.sha256("\n".join(manifests).encode()).hexdigest()[:16]
        if Technology.KUBERNETES in found:
            return seen
        last = self._before.found.get(Technology.KUBERNETES) if self._before else None
        if self._before and self._before.manifests_seen == seen and last is None:
            return seen
        if last in manifests:  # most likely still there: one file to open
            manifests.remove(last)
            manifests.insert(0, last)
        self._look_inside(found, Technology.KUBERNETES, manifests, self._is_kubernetes, self.MAX_MANIFESTS)
        return seen

    def _look_inside(self, found: dict, technology: Technology, paths, shows_it, limit: int = MAX_OTHERS) -> None:
        for path in paths[:limit]:
            try:
                text = self._project.read(path)
            except SourceUnreadable:
                continue
            if text and shows_it(text):
                found[technology] = path
                return

    @classmethod
    def _needs_django(cls, text: str) -> bool:
        return bool(cls.NEEDS_DJANGO.search(text))

    @classmethod
    def _describes_an_api(cls, text: str) -> bool:
        return bool(cls.DESCRIBES_AN_API.search(text)) or bool(re.match(r"\s*\{[^{]*\"(openapi|swagger)\"\s*:", text))

    @classmethod
    def _is_kubernetes(cls, text: str) -> bool:
        return bool(cls.OBJECT.search(text) and cls.OF_A_KIND.search(text))

    @classmethod
    def _is_own(cls, path: str) -> bool:
        inside = "/" + path
        return not any("/" + folder in inside for folder in cls.NOT_OURS + cls.TEST_DATA)

    @staticmethod
    def _matching(paths, globs) -> list[str]:
        """Paths matching a glob, ignoring case: one without a slash matches
        the file name alone."""
        found = []
        for path in paths:
            full = path.lower()
            name = full.rsplit("/", 1)[-1]
            if any(fnmatch.fnmatchcase(full if "/" in g else name, g) for g in globs):
                found.append(path)
        return found
