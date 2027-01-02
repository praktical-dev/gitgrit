from __future__ import annotations

import os
from pathlib import Path

from app.domain.evidence import SourceUnreadable

# Larger files are not read back: their evidence is unverifiable.
MAX_READ_BYTES = 2 * 1024 * 1024


class DirectorySource:
    """Files on disk: an artifact commit extracted for the run, read again
    by the host after the sandbox is gone."""

    def __init__(self, root: str | Path):
        self._root = Path(root).resolve()
        self._files: list[str] | None = None

    def files(self) -> list[str]:
        if self._files is None:
            found = []
            for dirpath, _, names in os.walk(self._root):
                for name in names:
                    found.append((Path(dirpath) / name).relative_to(self._root).as_posix())
            self._files = sorted(found)
        return self._files

    def read(self, path: str) -> str | None:
        target = (self._root / path).resolve()
        if not target.is_relative_to(self._root) or not target.is_file():
            return None
        if target.stat().st_size > MAX_READ_BYTES:
            raise SourceUnreadable(f"{path} is larger than {MAX_READ_BYTES // (1024 * 1024)} MB.")
        try:
            return target.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            raise SourceUnreadable(f"{path} is not a text file.") from None
