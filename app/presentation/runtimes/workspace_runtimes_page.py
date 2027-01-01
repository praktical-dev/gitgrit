from __future__ import annotations

from app.application.runtimes.workspace_runtimes import WorkspaceRuntimes
from app.domain.runtimes import RuntimePeriod
from app.presentation.runtimes.chart_tip import span_text
from app.presentation.runtimes.durations import seconds_text
from app.presentation.runtimes.time_chart import TimeChart


class WorkspaceRuntimesPage:
    """What the workspace's Run times page draws from ``WorkspaceRuntimes``."""

    def __init__(self, runtimes: WorkspaceRuntimes) -> None:
        self.r = runtimes
        self.periods = [RuntimePeriod.parse(k) for k in RuntimePeriod.CHOICES]

    @property
    def chart(self) -> TimeChart:
        buckets = self.r.run_time_per_bucket()
        width = self.r.period.bucket
        return TimeChart(
            starts=[b[0] for b in buckets],
            stacks=[(other, ai) for _, ai, other in buckets],
            colours=("bg-primary", "bg-secondary"),
            tips=[
                f"{span_text(start, width)}: {seconds_text(other + ai) if other + ai else 'no runs'}"
                f" of run time{f' ({seconds_text(ai)} AI)' if ai else ''}"
                for start, ai, other in buckets
            ],
            legend=("Not AI", "AI"),
            unit=seconds_text,
        )
