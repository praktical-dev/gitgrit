from __future__ import annotations

from typing import Protocol


class Source(Protocol):
    """The files of a project (or its repository) at the commit a run read,
    as the verifier sees them. Paths are relative to what the source covers.

    ``read`` returns a file's text, ``None`` when there is no such file, and
    raises ``SourceUnreadable`` when the file exists but cannot be read as
    text (binary, too large, the platform is down)."""

    def files(self) -> list[str]: ...

    def read(self, path: str) -> str | None: ...

