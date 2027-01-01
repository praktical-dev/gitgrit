from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class ChartMarker:
    """A moment marked on a ``TimeChart`` (a configuration change): a numbered
    flag at ``x`` (0-100 across the bars), explained under the chart."""

    number: int
    at: datetime
    x: float
    text: str
