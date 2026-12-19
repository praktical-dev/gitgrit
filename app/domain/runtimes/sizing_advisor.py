from __future__ import annotations

from dataclasses import dataclass

from app.domain.runtimes.cluster_capacity import ClusterCapacity
from app.domain.runtimes.host_sample_record import HostSampleRecord
from app.domain.runtimes.queue_replay import ReplayResult
from app.domain.runtimes.run_record import RunRecord
from app.domain.runtimes.sizing_hint import SizingHint
from app.domain.runtimes.spread import Spread
from app.domain.runtimes.wait_shares import WaitShares

# The rules on what held runs back look at the minutes when runs were waiting
# in line: a host that is busy while nobody waits is doing its job.
#
# A waiting minute is CPU-bound when work and steal together take this much of
# all CPU time; the host is CPU-bound when that holds for this share of the
# waiting minutes.
CPU_BUSY_PCT = 80.0
CPU_BOUND_SHARE = 0.25
# A minute is throttled when the hypervisor took this much CPU time (steal);
# the host was throttled when that lasted this many minutes in a row, or held
# for this share of all minutes.
STEAL_PCT = 20.0
THROTTLED_MINUTES = 30
THROTTLED_SHARE = 0.10
# Sandbox memory counts as full at this share of its budget, the CPU as idle
# under CPU_IDLE_PCT busy. Runs waited on memory when it was full and the CPU
# idle for MEMORY_BOUND_SHARE of the waiting minutes; on the configuration when
# every allowed sandbox was running, memory not full and the CPU idle, for
# SLOTS_BOUND_SHARE of them.
MEMORY_FULL_SHARE = 0.9
CPU_IDLE_PCT = 50.0
MEMORY_BOUND_SHARE = 0.25
SLOTS_BOUND_SHARE = 0.25
# Runs' memory limits are oversized when their 90th-percentile peak is under
# this share of the limit. A suggested limit leaves this much headroom over
# that peak, in steps of LIMIT_STEP_MB.
PEAK_UNDER_LIMIT_SHARE = 0.25
LIMIT_HEADROOM = 2.0
LIMIT_STEP_MB = 32


def _pct(share: float | None) -> str:
    return "not recorded" if share is None else f"{round(100 * share)}%"


def _seconds(value: float | None) -> str:
    if value is None:
        return "not recorded"
    if value == int(value):
        return f"{int(value)} s"
    return f"{value:.0f} s" if value >= 10 else f"{value:.1f} s"


@dataclass(frozen=True)
class SizingAdvisor:
    """Reads a period of host samples, runs and what-if replays, and says what
    would make standard runs wait less: more CPU, more memory, smaller run
    limits, or more runs at once. Each rule names the numbers it used."""

    samples: tuple[HostSampleRecord, ...]
    runs: tuple[RunRecord, ...]
    replays: tuple[ReplayResult, ...]
    plain_limit_mb: int
    target_wait_seconds: float
    capacity: ClusterCapacity | None = None  # the online workers, machine by machine

    def hints(self) -> list[SizingHint]:
        found = [h for h in (
            self._cpu_bound(),
            self._throttled(),
            self._memory_bound(),
            self._slots_bound(),
            self._limits_oversized(),
            self._waits(),
            self._shared_machine(),
            self._core_slot_taken(),
        ) if h is not None]
        return found

    def _waiting(self) -> list[HostSampleRecord]:
        return [s for s in self.samples if s.queue_waiting > 0]

    @staticmethod
    def _busy(sample: HostSampleRecord) -> float | None:
        if sample.cpu_busy_pct is None:
            return None
        return sample.cpu_busy_pct + (sample.cpu_steal_pct or 0)

    @staticmethod
    def _memory_full(sample: HostSampleRecord) -> bool:
        return bool(sample.sandbox_memory_budget_mb) and (
            sample.sandbox_memory_in_use_mb >= MEMORY_FULL_SHARE * sample.sandbox_memory_budget_mb
        )

    def _idle(self, sample: HostSampleRecord) -> bool:
        busy = self._busy(sample)
        return busy is None or busy < CPU_IDLE_PCT

    def _waiting_evidence(self, label: str, matching: list, waiting: list) -> tuple[str, str]:
        return (label, f"{len(matching)} of {len(waiting)} minutes with runs waiting ({_pct(len(matching) / len(waiting))})")

    def _cpu_bound(self) -> SizingHint | None:
        waiting = [s for s in self._waiting() if s.cpu_busy_pct is not None]
        if not waiting:
            return None
        busy = [s for s in waiting if self._busy(s) >= CPU_BUSY_PCT]
        if len(busy) / len(waiting) < CPU_BOUND_SHARE:
            return None
        return SizingHint(
            level="act",
            title="CPU-bound",
            detail=(
                "When runs waited, the CPUs were close to full, so running more at once would "
                "only make each run slower. More vCPUs, on an instance that is not burstable, "
                "help more than more memory."
            ),
            evidence=(
                self._waiting_evidence("CPU busy + steal ≥ 80%", busy, waiting),
                ("Median CPU busy + steal while runs waited", f"{Spread.of(self._busy(s) for s in waiting).median:.0f}%"),
            ),
        )

    def _throttled(self) -> SizingHint | None:
        cpu = [s for s in self.samples if s.cpu_steal_pct is not None]
        if not cpu:
            return None
        stolen = [s for s in cpu if s.cpu_steal_pct >= STEAL_PCT]
        longest, streak, longest_start, streak_start = 0, 0, None, None
        for sample in cpu:
            if sample.cpu_steal_pct >= STEAL_PCT:
                streak_start = streak_start if streak else sample.taken_at
                streak += 1
                if streak > longest:
                    longest, longest_start = streak, streak_start
            else:
                streak = 0
        share = len(stolen) / len(cpu)
        if longest < THROTTLED_MINUTES and share < THROTTLED_SHARE:
            return None
        evidence = [
            ("Minutes with steal ≥ 20%", f"{len(stolen)} of {len(cpu)} ({_pct(share)})"),
            ("Highest steal", f"{max(s.cpu_steal_pct for s in cpu):.0f}%"),
        ]
        if longest_start is not None:
            evidence.append(("Longest stretch", f"{longest} minutes in a row, from {longest_start:%b %-d %H:%M} UTC"))
        return SizingHint(
            level="act",
            title="Throttled by the cloud",
            detail=(
                "For a stretch of the period the hypervisor took CPU time away (steal). On a "
                "burstable instance this is what running out of CPU credits looks like: the "
                "host drops to its baseline, a fraction of its vCPUs, just when it is busiest. "
                "A non-burstable instance, or unlimited credits, removes it."
            ),
            evidence=tuple(evidence),
        )

    def _memory_bound(self) -> SizingHint | None:
        waiting = self._waiting()
        if not waiting:
            return None
        full = [s for s in waiting if self._memory_full(s) and self._idle(s)]
        if len(full) / len(waiting) < MEMORY_BOUND_SHARE:
            return None
        spare = [s.memory_available_mb for s in full if s.memory_available_mb is not None]
        evidence = [self._waiting_evidence("Sandbox memory full while the CPU was under 50%", full, waiting)]
        if spare:
            evidence.append(("Host memory still free in those minutes (median)", f"{Spread.of(spare).median:.0f} MB"))
        return SizingHint(
            level="act",
            title="Waiting on memory, not CPU",
            detail=(
                "Runs waited because the sandbox memory budget was used up while the CPUs "
                "had room. Raise SANDBOX_MEMORY_BUDGET if the host has memory free, lower "
                "the runs' limits, or give the host more memory."
            ),
            evidence=tuple(evidence),
        )

    def _slots_bound(self) -> SizingHint | None:
        waiting = [s for s in self._waiting() if s.most_sandboxes]
        if not waiting:
            return None
        held = [s for s in waiting
                if s.sandboxes_running >= s.most_sandboxes and not self._memory_full(s) and self._idle(s)]
        if len(held) / len(waiting) < SLOTS_BOUND_SHARE:
            return None
        allowed = sorted({s.most_sandboxes for s in held})
        return SizingHint(
            level="act",
            title="Held back by the configuration",
            detail=(
                "Runs waited while every sandbox the configuration allows was busy, yet the "
                "CPUs and the memory budget had room. Let more run at once: more runs per "
                "job (SANDBOX_RUNS_PER_JOB) or more worker jobs (--concurrency)."
            ),
            evidence=(
                self._waiting_evidence("All allowed sandboxes running, CPU under 50%, memory not full", held, waiting),
                ("Sandboxes allowed at once in those minutes", ", ".join(str(a) for a in allowed)),
            ),
        )

    def _limits_oversized(self) -> SizingHint | None:
        plain = [r.peak_memory_mb for r in self.runs if r.uses_llm is False and r.peak_memory_mb is not None]
        if not plain:
            return None
        peak = Spread.of(plain)
        if peak.p90 >= PEAK_UNDER_LIMIT_SHARE * self.plain_limit_mb:
            return None
        suggested = max(LIMIT_STEP_MB, -(-int(peak.p90 * LIMIT_HEADROOM) // LIMIT_STEP_MB) * LIMIT_STEP_MB)
        return SizingHint(
            level="watch",
            title="Plain runs use far less memory than their limit",
            detail=(
                f"Plain runs are held to {self.plain_limit_mb} MB, and the budget counts that "
                f"limit for each run. Their peaks are much lower, so a limit of about "
                f"{suggested} MB would fit {self.plain_limit_mb // suggested}× as many runs "
                "in the same budget. Measured inside the sandbox, so the sandbox's own "
                "overhead comes on top: lower it in steps."
            ),
            evidence=(
                ("Plain runs with a recorded peak", str(peak.count)),
                ("Peak memory, 90th percentile", f"{peak.p90:.0f} MB"),
                ("Peak memory, highest", f"{peak.max:.0f} MB"),
                ("Plain run limit", f"{self.plain_limit_mb} MB"),
            ),
        )

    def _waits(self) -> SizingHint | None:
        waits = Spread.of(r.wait_seconds for r in self.runs)
        if waits.count == 0:
            return None
        target = self.target_wait_seconds
        shares = WaitShares.of((r.wait_seconds for r in self.runs), target)
        evidence = [
            ("Runs with a recorded wait", str(waits.count)),
            ("Wait, median / 90th percentile / longest",
             f"{_seconds(waits.median)} / {_seconds(waits.p90)} / {_seconds(waits.max)}"),
            (f"Started within {_seconds(target)} / within {_seconds(shares.quick_seconds)}",
             f"{_pct(shares.within_target)} / {_pct(shares.within_quick)}"),
        ]
        if waits.p90 <= target:
            return SizingHint(
                level="fine",
                title=f"Waits are within {_seconds(target)}",
                detail="Nine runs in ten started within the target. Nothing to change for waiting.",
                evidence=tuple(evidence),
            )
        meeting = [r for r in self.replays if r.meets(target)]
        if meeting:
            best = min(meeting, key=lambda r: (r.config.slots * r.config.budget_mb, r.config.slots))
            evidence.append((f"Replayed with {best.config.label} (estimate)",
                             f"90th percentile wait {_seconds(best.wait.p90)}, "
                             f"{_pct(best.shares.within_quick)} within {_seconds(best.shares.quick_seconds)}"))
            detail = (
                f"Nine runs in ten should start within {_seconds(target)}, and they did not. "
                f"Replaying the period's runs, the smallest configuration tried that meets it "
                f"is {best.config.label}. An estimate: it assumes runs take as long as they did."
            )
        else:
            detail = (
                f"Nine runs in ten should start within {_seconds(target)}, and they did not. "
                "None of the configurations replayed meets it: runs need to get faster, or "
                "the host bigger than any tried."
            )
        return SizingHint(level="act", title=f"Waits are over {_seconds(target)}", detail=detail, evidence=tuple(evidence))

    def _core_slot_taken(self) -> SizingHint | None:
        """Standards waited while a slot of a worker that runs them ran
        something else. With standards on their own core worker this should
        be rare; the background worker's jobs never count."""
        taken = [
            s for s in self.samples
            if s.jobs and s.queue_waiting > 0 and s.role == "core"
            and any(queue != "standards" for _task, queue in s.jobs)
        ]
        if not taken:
            return None
        others: dict[str, int] = {}
        for sample in taken:
            for task, queue in sample.jobs:
                if queue != "standards":
                    others[task] = others.get(task, 0) + 1
        waiting = [s for s in self._waiting() if s.jobs is not None and s.role == "core"]
        evidence = [("Minutes with standards waiting", f"{len(taken)} of {len(waiting)} had a core slot on other work")]
        evidence += [(task, f"in a core slot for {n} of those minutes") for task, n in
                     sorted(others.items(), key=lambda kv: -kv[1])]
        return SizingHint(
            level="watch",
            title="Standards waited while a core slot ran something else",
            detail=(
                "Runs waited for a slot of the core worker while one of its slots ran other work: "
                "notifications or housekeeping. A job that holds a core slot long belongs on the "
                "background worker's queue."
            ),
            evidence=tuple(evidence),
        )

    def _shared_machine(self) -> SizingHint | None:
        """Several workers that serve the same queues (standards) on one
        machine share its sandbox memory budget (the gate is machine-wide):
        fine, as long as they agree on it. A core worker and a background
        worker side by side are the plan, not a finding: the background one
        runs no standards and is not counted (``ClusterCapacity``)."""
        if self.capacity is None or not self.capacity.shared_machines:
            return None
        differ = [m for m in self.capacity.shared_machines if m.budgets_differ]
        evidence = tuple(
            (m.label, f"{m.workers} workers, {m.slots} runs at once, {m.budget_mb} MB budget between them"
             + (" (their budgets differ)" if m.budgets_differ else ""))
            for m in self.capacity.shared_machines
        )
        if differ:
            return SizingHint(
                level="act",
                title="Workers on one machine disagree on its budget",
                detail=(
                    "Workers on the same machine share one sandbox memory budget, but were given "
                    "different SANDBOX_MEMORY_BUDGET values, so each judges what fits by its own. "
                    "Give them the same value."
                ),
                evidence=evidence,
            )
        return SizingHint(
            level="watch",
            title="Several workers serving standards share a machine",
            detail=(
                "They share its sandbox memory budget, so a second worker there adds job slots, "
                "not memory. For more room, add the worker on its own machine."
            ),
            evidence=evidence,
        )
