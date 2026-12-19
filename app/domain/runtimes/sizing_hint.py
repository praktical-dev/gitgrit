from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SizingHint:
    """One conclusion about the host's size, in plain words, with the numbers
    it rests on (label, value) so a person can check it. ``level`` is "act"
    (worth changing), "watch" or "fine"."""

    level: str
    title: str
    detail: str
    evidence: tuple[tuple[str, str], ...]
