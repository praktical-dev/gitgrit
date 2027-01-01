from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PickGroup:
    """A label or a stack on the report form: ticking it picks everything in
    it, now and later."""

    id: str
    name: str
    size: int
    picked: bool
