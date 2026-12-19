from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MapModelOption:
    key: str
    label: str
    group: str
