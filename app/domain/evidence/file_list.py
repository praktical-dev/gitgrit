from __future__ import annotations

import hashlib
from dataclasses import dataclass


@dataclass(frozen=True)
class FileList:
    """The files GitGrit looked through to find that one is absent (rule 6):
    their paths, sorted and capped, how many there were, and a hash of them
    all."""

    paths: tuple[str, ...]
    total: int
    sha256: str

    @classmethod
    def of(cls, files: list[str], most: int) -> FileList:
        ordered = sorted(files)
        digest = hashlib.sha256("\n".join(ordered).encode("utf-8", "surrogatepass")).hexdigest()
        return cls(tuple(ordered[:most]), len(ordered), digest)
