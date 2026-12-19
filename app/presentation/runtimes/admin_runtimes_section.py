from __future__ import annotations

from app.application.runtimes.queue_now import QueueNow
from app.application.runtimes.system_runtimes import SystemRuntimes
from app.domain.runtimes import RuntimePeriod
from app.presentation.runtimes.chart_tip import span_text
from app.presentation.runtimes.durations import seconds_text
from app.presentation.runtimes.time_chart import TimeChart

# How many standards and workspaces the admin tables list.
ROWS_SHOWN = 15


class AdminRuntimesSection:
    """The admin Run times section: the queue now, waits, throughput and
    runtimes across every workspace."""

    def __init__(self, runtimes: SystemRuntimes, queue: QueueNow) -> None:
        self.r = runtimes
        self.queue = queue
        self.periods = [RuntimePeriod.parse(k) for k in RuntimePeriod.CHOICES]

    @property
    def by_standard(self):
        return self.r.by_standard.groups[:ROWS_SHOWN]

    @property
    def by_workspace(self):
        return self.r.by_workspace.groups[:ROWS_SHOWN]

    @property
    def throughput_chart(self) -> TimeChart:
        buckets = self.r.throughput_per_bucket()
        width = self.r.period.bucket
        return TimeChart(
            starts=[b for b, _ in buckets],
            stacks=[(count,) for _, count in buckets],
            colours=("bg-primary",),
            tips=[f"{span_text(start, width)}: {count} runs finished" for start, count in buckets],
            unit=lambda v: f"{v:.0f} runs",
        )

    @property
    def wait_chart(self) -> TimeChart:
        buckets = self.r.wait_per_bucket()
        width = self.r.period.bucket
        return TimeChart(
            starts=[b[0] for b in buckets],
            stacks=[(median,) for _, median, _ in buckets],
            colours=("bg-warning",),
            line=[longest for _, _, longest in buckets],
            tips=[
                f"{span_text(start, width)}: "
                + (f"median wait {seconds_text(median)}, longest {seconds_text(longest)}" if median is not None else "no runs")
                for start, median, longest in buckets
            ],
            legend=("Median wait",),
            line_legend="Longest wait",
            unit=seconds_text,
        )
