from __future__ import annotations

import json
import shutil
from functools import cached_property
from pathlib import Path


class DownloadedCommit:
    """A commit's files in a directory of the host, which the sandbox reads
    too (``providers.downloaded`` in its image): every path the commit has in
    ``files.json``, and under ``files`` the ones that were kept."""

    def __init__(self, directory: str | Path):
        self.directory = Path(directory)
        self._files_dir = self.directory / "files"

    def write_listing(self, paths) -> None:
        self._files_dir.mkdir(exist_ok=True)
        (self.directory / "files.json").write_text(json.dumps(sorted(paths)))

    def write(self, path: str, content: bytes) -> None:
        target = (self._files_dir / path).resolve()
        if not target.is_relative_to(self._files_dir.resolve()):
            raise ValueError(f"{path!r} points outside the repository.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)

    @cached_property
    def paths(self) -> list[str]:
        return json.loads((self.directory / "files.json").read_text())

    def kept(self, path: str) -> Path | None:
        """The file on disk; None when it has to be read elsewhere."""
        if path not in self._listed:
            return None
        target = self._files_dir / path
        return target if target.is_file() else None

    def has(self, path: str) -> bool:
        return path in self._listed

    def remove(self) -> None:
        shutil.rmtree(self.directory, ignore_errors=True)

    @cached_property
    def _listed(self) -> frozenset[str]:
        return frozenset(self.paths)
