from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass


@dataclass(frozen=True)
class FilterSubject:
    """What the filters are asked about: a project, and the change it would
    be checked for. ``None`` is always "not known", or "no such thing"."""

    # None: not read yet, so any standard may be for it.
    languages: Collection[str] | None = None
    technologies: Collection[str] | None = None
    # None: someone asked for the run, so the kind of event doesn't matter.
    event: str | None = None
    ref: str | None = None
    # The branch a pull request goes into.
    target_ref: str | None = None
