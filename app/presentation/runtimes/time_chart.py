from __future__ import annotations

from datetime import datetime
from typing import Sequence

from app.presentation.runtimes.time_column import TimeColumn


class TimeChart:
    """Bars over time, oldest on the left, each made of stacked segments,
    with an optional line on the same scale (a limit or a total, such as the
    memory budget over the memory in use). Drawn by
    ``partials/runtimes/time_chart.html`` with the delivery charts' hover
    behaviour (``static/app/delivery_chart.js``)."""

    def __init__(
        self,
        starts: Sequence[datetime],
        stacks: Sequence[Sequence[float | None]],
        colours: Sequence[str],
        tips: Sequence[str],
        line: Sequence[float | None] | None = None,
        legend: Sequence[str] = (),
        line_legend: str = "",
        scale_max: float | None = None,
    ) -> None:
        self.has_line = line is not None and any(v is not None for v in line)
        line = list(line) if line is not None else [None] * len(starts)
        top = scale_max or max(
            [sum(v or 0 for v in stack) for stack in stacks] + [v or 0 for v in line] + [0]
        )
        width = 100 / len(starts) if starts else 0
        self.columns = [
            TimeColumn(
                starts=start,
                segments=tuple(
                    (round(100 * (value or 0) / top, 2) if top else 0, colour)
                    for value, colour in zip(stack, colours)
                ),
                tip=tip,
                x=round(width * (index + 0.5), 2),
                line_y=None if line_value is None or not top else round(100 - 100 * line_value / top, 2),
                empty=not any(stack),
            )
            for index, (start, stack, tip, line_value) in enumerate(zip(starts, stacks, tips, line))
        ]
        self.legend = tuple(zip(legend, colours))
        self.line_legend = line_legend

    @property
    def points(self) -> str:
        return " ".join(f"{c.x},{c.line_y}" for c in self.columns if c.line_y is not None)
