from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FileLink:
    """A file evidence names, and where it opens: on the Git platform, in
    GitGrit for an uploaded build, or nowhere (empty ``url``)."""

    path: str
    url: str
