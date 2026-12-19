from __future__ import annotations

from app.application.runtimes.host_sizing import REPLAY_BUDGETS_MB, REPLAY_SLOTS, HostSizing
from app.domain.runtimes import RuntimePeriod, Spread
from app.presentation.runtimes.chart_tip import span_text
from app.presentation.runtimes.durations import seconds_text
from app.presentation.runtimes.sizes import megabytes_text
from app.presentation.runtimes.time_chart import TimeChart


def _avg(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def _max(values):
    values = [v for v in values if v is not None]
    return max(values) if values else None


class HostSizingSection:
    """The admin Host & sizing section: the configuration in force, the
    host's minute samples as charts, the what-if replay and the hints."""

    def __init__(self, sizing: HostSizing) -> None:
        self.s = sizing
        self.periods = [RuntimePeriod.parse(k) for k in RuntimePeriod.CHOICES]
        self.replays = sizing.replays()
        self.hints = sizing.hints(self.replays)
        self._buckets = sizing.buckets()
        self.markers = [(c.at, c.text) for c in sizing.config_changes]

    @property
    def sample_count(self) -> int:
        return len(self.s.samples)

    @property
    def cpu_summary(self):
        cpu = [x.cpu_busy_pct for x in self.s.samples]
        return Spread.of(cpu), Spread.of(x.cpu_steal_pct for x in self.s.samples)

    def _tip(self, start, text):
        return f"{span_text(start, self.s.period.bucket)}: {text}"

    @property
    def cpu_chart(self) -> TimeChart:
        rows = [(start, _avg(x.cpu_busy_pct for x in group), _avg(x.cpu_steal_pct for x in group))
                for start, group in self._buckets]
        return TimeChart(
            starts=[r[0] for r in rows],
            stacks=[(busy, steal) for _, busy, steal in rows],
            colours=("bg-primary", "bg-error"),
            tips=[self._tip(s, f"CPU busy {busy:.0f}%, steal {steal or 0:.0f}% (average)" if busy is not None else "no samples")
                  for s, busy, steal in rows],
            legend=("Busy", "Steal"),
            scale_max=100,
            unit=lambda v: f"{v:.0f}%",
            markers=self.markers,
        )

    @property
    def memory_chart(self) -> TimeChart:
        rows = [(start, _max(x.memory_used_mb for x in group), _max(x.memory_total_mb for x in group))
                for start, group in self._buckets]
        return TimeChart(
            starts=[r[0] for r in rows],
            stacks=[(used,) for _, used, _ in rows],
            colours=("bg-primary",),
            line=[total for _, _, total in rows],
            tips=[self._tip(s, f"{used} MB used of {total} MB (highest)" if used is not None else "not recorded")
                  for s, used, total in rows],
            legend=("Host memory used",),
            line_legend="Host memory",
            unit=megabytes_text,
            markers=self.markers,
        )

    @property
    def sandbox_memory_chart(self) -> TimeChart:
        rows = [(start, _max(x.sandbox_memory_in_use_mb for x in group), _max(x.sandbox_memory_budget_mb for x in group))
                for start, group in self._buckets]
        return TimeChart(
            starts=[r[0] for r in rows],
            stacks=[(used,) for _, used, _ in rows],
            colours=("bg-secondary",),
            line=[budget for _, _, budget in rows],
            tips=[self._tip(s, f"{used} MB of a {budget} MB budget (highest)" if budget else "no samples")
                  for s, used, budget in rows],
            legend=("Sandbox memory in use",),
            line_legend="Budget",
            unit=megabytes_text,
            markers=self.markers,
        )

    @property
    def sandboxes_chart(self) -> TimeChart:
        rows = [(start, _max(x.sandboxes_running for x in group), _max(x.most_sandboxes for x in group))
                for start, group in self._buckets]
        return TimeChart(
            starts=[r[0] for r in rows],
            stacks=[(running,) for _, running, _ in rows],
            colours=("bg-accent",),
            line=[most for _, _, most in rows],
            tips=[self._tip(s, f"{running} running, {most if most is not None else '?'} allowed (highest)" if running is not None else "no samples")
                  for s, running, most in rows],
            legend=("Sandboxes running",),
            line_legend="Allowed at once",
            unit=lambda v: f"{v:.0f}" if v >= 10 or v == int(v) else f"{v:.1f}",
            markers=self.markers,
        )

    @property
    def queue_chart(self) -> TimeChart:
        rows = [(start, _max(x.queue_waiting for x in group)) for start, group in self._buckets]
        return TimeChart(
            starts=[r[0] for r in rows],
            stacks=[(waiting,) for _, waiting in rows],
            colours=("bg-warning",),
            tips=[self._tip(s, f"{waiting} runs waiting (highest)" if waiting is not None else "no samples") for s, waiting in rows],
            unit=lambda v: f"{v:.0f} runs" if v >= 10 or v == int(v) else f"{v:.1f}",
            markers=self.markers,
        )

    @property
    def replay_grid(self):
        """Rows per memory budget, a cell (result, meets the target) per slot count."""
        by = {(r.config.slots, r.config.budget_mb): r for r in self.replays}
        target = self.s.target_wait_seconds
        return [
            (budget, [(by[(slots, budget)], by[(slots, budget)].meets(target)) for slots in REPLAY_SLOTS])
            for budget in REPLAY_BUDGETS_MB
        ]

    @property
    def replay_slots(self):
        return REPLAY_SLOTS

    @property
    def target_text(self) -> str:
        return seconds_text(self.s.target_wait_seconds)

    @property
    def replayed_runs(self) -> int:
        return len(self.s.replay_runs())
