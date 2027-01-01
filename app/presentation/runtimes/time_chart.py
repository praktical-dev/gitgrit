from __future__ import annotations

from bisect import bisect_right
from datetime import datetime
from typing import Callable, Sequence

from app.presentation.runtimes.chart_marker import ChartMarker
from app.presentation.runtimes.time_column import TimeColumn


def _count(value: float) -> str:
    return f"{value:.0f}" if value >= 10 or value == int(value) else f"{value:.1f}"


class TimeChart:
    """Bars over time, oldest on the left, each made of stacked segments,
    with an optional line on the same scale (a limit or a total, such as the
    memory budget over the memory in use), values on the vertical axis (the
    top and the middle, in ``unit``), and numbered markers for moments such
    as a configuration change. Drawn by ``partials/runtimes/time_chart.html``
    with the delivery charts' hover behaviour (``static/app/delivery_chart.js``)."""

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
        unit: Callable[[float], str] = _count,
        markers: Sequence[tuple[datetime, str]] = (),
    ) -> None:
        self.has_line = line is not None and any(v is not None for v in line)
        line = list(line) if line is not None else [None] * len(starts)
        top = scale_max or max(
            [sum(v or 0 for v in stack) for stack in stacks] + [v or 0 for v in line] + [0]
        )
        self.top = top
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
        # The vertical axis: the top of the scale and its middle, with units.
        self.axis = ((unit(top), unit(top / 2)) if top else ())
        starts = list(starts)
        self.markers = tuple(
            ChartMarker(number=n, at=at, x=round(width * bisect_right(starts, at) - width / 2, 2), text=text)
            for n, (at, text) in enumerate(
                ((at, text) for at, text in markers if starts and at >= starts[0]), start=1
            )
        )

    @property
    def points(self) -> str:
        return " ".join(f"{c.x},{c.line_y}" for c in self.columns if c.line_y is not None)
