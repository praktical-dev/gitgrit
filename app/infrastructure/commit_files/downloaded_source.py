from __future__ import annotations

from app.domain.evidence import SourceUnreadable
from app.infrastructure.commit_files.downloaded_commit import DownloadedCommit


class DownloadedSource:
    """A downloaded commit as evidence is verified against it; what was not
    kept is read from ``platform``."""

    def __init__(self, commit: DownloadedCommit, platform):
        self._commit = commit
        self._platform = platform

    def files(self) -> list[str]:
        return self._commit.paths

    def read(self, path: str) -> str | None:
        if not self._commit.has(path):
            return None
        kept = self._commit.kept(path)
        if kept is None:
            return self._platform.read(path)
        try:
            return kept.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            raise SourceUnreadable(f"{path} is not a text file.") from None
