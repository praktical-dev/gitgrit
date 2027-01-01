from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class TimeColumn:
    """One bar of a ``TimeChart``: its stacked segments (height %, colour
    class) from the bottom up, its tooltip, and its point on the chart's
    line (y in a 0–100 box, None for no point)."""

    starts: datetime
    segments: tuple[tuple[float, str], ...]
    tip: str
    x: float
    line_y: float | None
    empty: bool
