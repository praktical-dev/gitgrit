from __future__ import annotations

from app.domain.evidence.source import Source
from app.domain.projects.root_path import RootPath


class RootedSource:
    """A project's files inside its repository's (rule 2): paths relative to
    the project's root path, the way the standard saw them."""

    def __init__(self, repository: Source, root: RootPath):
        self._repository = repository
        self._root = root

    def files(self) -> list[str]:
        if self._root.is_repository_root:
            return self._repository.files()
        inside = (self._root.to_project(p) for p in self._repository.files())
        return [p for p in inside if p]

    def read(self, path: str) -> str | None:
        return self._repository.read(self._root.to_repository(path))
