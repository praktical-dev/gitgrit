from __future__ import annotations

from app.application.delivery import DeliverySyncSpread
from app.application.runtimes.host_sizing import REPLAY_BUDGETS_MB, REPLAY_SLOTS, HostSizing
from app.domain.runtimes import RuntimePeriod, Spread
from app.presentation.runtimes.chart_tip import span_text
from app.presentation.runtimes.durations import seconds_text
from app.presentation.runtimes.sizes import megabytes_text
from app.presentation.runtimes.time_chart import TimeChart

# A colour per machine on the stacked charts, in the order the machines are named.
HOST_COLOURS = ("bg-primary", "bg-secondary", "bg-accent", "bg-info", "bg-success", "bg-warning")


def _avg(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def _max(values):
    values = [v for v in values if v is not None]
    return max(values) if values else None


def _count(value: float) -> str:
    return f"{value:.0f}" if value >= 10 or value == int(value) else f"{value:.1f}"


class HostSizingSection:
    """The admin Host & sizing section: the workers and the cluster's
    capacity, what changed, the hints, the what-if replay, and each machine's
    minute samples as charts (stacked by machine, with totals)."""

    def __init__(self, sizing: HostSizing) -> None:
        self.s = sizing
        self.periods = [RuntimePeriod.parse(k) for k in RuntimePeriod.CHOICES]
        self.replays = sizing.replays()
        self.hints = sizing.hints(self.replays)
        self._buckets = sizing.buckets()
        self.changes = sizing.changes
        self.markers = [(c.at, c.text) for c in self.changes]
        self.machines = sizing.machines
        self.colours = {key: HOST_COLOURS[i % len(HOST_COLOURS)] for i, (key, _) in enumerate(self.machines)}
        self.sync_spread = DeliverySyncSpread.now()

    @property
    def sync_spread_bars(self) -> list[tuple[int, int, int]]:
        """(minute, projects, height %) per minute of the sync interval."""
        top = self.sync_spread.busiest or 1
        return [(minute, n, round(100 * n / top)) for minute, n in enumerate(self.sync_spread.counts)]

    # --- Workers --------------------------------------------------------------

    @property
    def workers(self):
        """(worker, its status) online first, then the most recently seen."""
        order = {"online": 0, "offline": 1, "stopped": 2}
        rows = [(w, self.s.status(w)) for w in self.s.workers]
        return sorted(rows, key=lambda row: (order[row[1]], row[0].hostname, -row[0].last_seen.timestamp()))

    @property
    def worker_machines(self):
        """(machine id, its hostnames, [(worker, status)]) machine by machine,
        each machine's core worker before its background one."""
        groups: dict[str, list] = {}
        for worker, status in self.workers:
            groups.setdefault(worker.machine, []).append((worker, status))
        order = {"online": 0, "offline": 1, "stopped": 2}
        result = []
        for machine, rows in groups.items():
            rows.sort(key=lambda r: (order[r[1]], r[0].settings.role != "core", -r[0].last_seen.timestamp()))
            hostnames = ", ".join(sorted({w.hostname for w, _ in rows}))
            result.append((machine, hostnames, rows))
        return sorted(result, key=lambda g: (order[g[2][0][1]], g[1]))

    @property
    def slot_time(self):
        """Each worker's slot time over the period by job type, as (worker
        slot time, [(task, minutes, share %, bar %)])."""
        rows = []
        for w in self.s.slot_time.workers:
            rows.append((w, [(task, n, round(100 * share)) for task, n, share in w.tasks]))
        return rows

    @property
    def capacity(self):
        return self.s.capacity

    @property
    def sample_count(self) -> int:
        return len(self.s.samples)

    def _tip(self, start, text):
        return f"{span_text(start, self.s.period.bucket)}: {text}"

    def _per_machine(self, group, value, pick=_max):
        """{machine: the value of its samples in a span}."""
        by = {}
        for sample in group:
            by.setdefault(sample.machine, []).append(value(sample))
        return {machine: pick(values) for machine, values in by.items()}

    def _stacked(self, value, line_value, text, unit, legend_line, pick=_max):
        rows = []
        for start, group in self._buckets:
            values = self._per_machine(group, value, pick)
            lines = self._per_machine(group, line_value) if line_value else {}
            rows.append((start, values, sum(v for v in lines.values() if v is not None) if lines else None))
        names = dict(self.machines)
        return TimeChart(
            starts=[r[0] for r in rows],
            stacks=[tuple(values.get(key) for key, _ in self.machines) for _, values, _ in rows],
            colours=tuple(self.colours[key] for key, _ in self.machines),
            line=[line for _, _, line in rows] if line_value else None,
            tips=[
                self._tip(start, "; ".join(f"{names[k]} {text(v)}" for k, v in values.items() if v is not None)
                          + (f" (total {unit(sum(v for v in values.values() if v is not None))}"
                             + (f" of {unit(line)})" if line else ")") if len(values) > 1 else "")
                          if values else "no samples")
                for start, values, line in rows
            ],
            legend=tuple(name for _, name in self.machines),
            line_legend=legend_line,
            unit=unit,
            markers=self.markers,
        )

    # --- Charts ---------------------------------------------------------------

    @property
    def cpu_charts(self) -> list[tuple[str, TimeChart]]:
        """CPU per machine: busy and steal, averaged over each span."""
        charts = []
        for key, name in self.machines:
            rows = []
            for start, group in self._buckets:
                mine = [x for x in group if x.machine == key]
                rows.append((start, _avg(x.cpu_busy_pct for x in mine), _avg(x.cpu_steal_pct for x in mine)))
            charts.append((name, TimeChart(
                starts=[r[0] for r in rows],
                stacks=[(busy, steal) for _, busy, steal in rows],
                colours=("bg-primary", "bg-error"),
                tips=[self._tip(s, f"CPU busy {busy:.0f}%, steal {steal or 0:.0f}% (average)" if busy is not None else "no samples")
                      for s, busy, steal in rows],
                legend=("Busy", "Steal"),
                scale_max=100,
                unit=lambda v: f"{v:.0f}%",
                markers=self.markers,
            )))
        return charts

    @property
    def memory_chart(self) -> TimeChart:
        return self._stacked(lambda x: x.memory_used_mb, lambda x: x.memory_total_mb,
                             lambda v: f"{megabytes_text(v)} used", megabytes_text, "Memory of all machines")

    @property
    def sandbox_memory_chart(self) -> TimeChart:
        return self._stacked(lambda x: x.sandbox_memory_in_use_mb, lambda x: x.sandbox_memory_budget_mb,
                             lambda v: f"{megabytes_text(v)} in sandboxes", megabytes_text, "Budgets of all machines")

    @property
    def sandboxes_chart(self) -> TimeChart:
        return self._stacked(lambda x: x.sandboxes_running, lambda x: x.most_sandboxes,
                             lambda v: f"{_count(v)} running", _count, "Allowed at once, all machines")

    @property
    def queue_chart(self) -> TimeChart:
        # One queue for every worker: each samples the same number, so the highest.
        rows = [(start, _max(x.queue_waiting for x in group)) for start, group in self._buckets]
        return TimeChart(
            starts=[r[0] for r in rows],
            stacks=[(waiting,) for _, waiting in rows],
            colours=("bg-warning",),
            tips=[self._tip(s, f"{waiting} runs waiting (highest)" if waiting is not None else "no samples") for s, waiting in rows],
            unit=lambda v: f"{_count(v)} runs",
            markers=self.markers,
        )

    # --- What if --------------------------------------------------------------

    @property
    def replay_grid(self):
        """Rows per memory budget, a cell (result, meets the target) per slot count."""
        target = self.s.target_wait_seconds
        by = {(r.config.slots, r.config.budget_mb): r for r in self.replays if not hasattr(r.config, "machines")}
        return [
            (budget, [(by[(slots, budget)], by[(slots, budget)].meets(target)) for slots in REPLAY_SLOTS])
            for budget in REPLAY_BUDGETS_MB
        ]

    @property
    def cluster_replays(self):
        """(result, meets the target) for the cluster now and with one more machine."""
        target = self.s.target_wait_seconds
        return [(r, r.meets(target)) for r in self.replays if hasattr(r.config, "machines")]

    @property
    def replay_slots(self):
        return REPLAY_SLOTS

    @property
    def target_text(self) -> str:
        return seconds_text(self.s.target_wait_seconds)

    @property
    def replayed_runs(self) -> int:
        return len(self.s.replay_runs())
