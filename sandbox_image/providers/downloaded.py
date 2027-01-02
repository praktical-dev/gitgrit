from __future__ import annotations

import json
import posixpath
from pathlib import Path

from providers.base import BaseProvider

# Where the host mounts a repository's downloaded commit (read-only).
REPOSITORY_ROOT = "/repository"


class DownloadedProvider(BaseProvider):
    """A GitHub or GitLab repository whose commit the host downloaded once for
    the whole job. Files come from there; the few the host did not keep, and
    everything that isn't a file, from ``platform``."""

    def __init__(self, platform: BaseProvider, root: str = REPOSITORY_ROOT) -> None:
        self.platform = platform
        self._files_dir = Path(root) / "files"
        self._files: list[str] = json.loads((Path(root) / "files.json").read_text())
        self._listed = set(self._files)

    @staticmethod
    def is_there(root: str = REPOSITORY_ROOT) -> bool:
        return (Path(root) / "files.json").is_file()

    def _kept(self, path: str) -> Path | None:
        target = self._files_dir / path
        return target if target.is_file() else None

    def list_files(self) -> list[str]:
        return list(self._files)

    def get_file_content(self, path: str) -> str | None:
        path = posixpath.normpath(path.lstrip("/"))
        if path not in self._listed:
            return None
        kept = self._kept(path)
        if kept is None:
            return self.platform.get_file_content(path)
        try:
            return kept.read_bytes().decode()
        except UnicodeDecodeError:
            return None  # binary

    def get_file_size(self, path: str) -> int | None:
        path = posixpath.normpath(path.lstrip("/"))
        kept = self._kept(path) if path in self._listed else None
        return kept.stat().st_size if kept else self.platform.get_file_size(path)

    def get_languages(self) -> dict[str, float]:
        return self.platform.get_languages()

    def get_members(self) -> list[dict]:
        return self.platform.get_members()

    def get_contributors(self) -> list[dict]:
        return self.platform.get_contributors()

    def get_default_branch(self) -> str:
        return self.platform.get_default_branch()

    def get_topics(self) -> list[str]:
        return self.platform.get_topics()

    def get_metadata(self) -> dict:
        return self.platform.get_metadata()

    def get_file_last_commit_date(self, path: str) -> str | None:
        return self.platform.get_file_last_commit_date(path)
