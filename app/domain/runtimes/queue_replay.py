from __future__ import annotations

import heapq
from collections import deque

from app.domain.runtimes.queue_config import QueueConfig
from app.domain.runtimes.replay_result import ReplayResult
from app.domain.runtimes.replay_run import ReplayRun
from app.domain.runtimes.spread import Spread
from app.domain.sandbox_runs.sandbox_memory_budget import SandboxMemoryBudget


class QueueReplay:
    """What-if: the period's real runs, queued when they were and running as
    long as they did, through a queue with ``config``'s slots and memory
    budget. First in, first out: a run that does not fit holds the ones behind
    it, the way the worker takes jobs. It is an estimate: it assumes each run
    takes as long as it did, so on a host that is short of CPU, more runs at
    once would each run slower than this shows."""

    def __init__(self, config: QueueConfig) -> None:
        self.config = config
        self.budget = SandboxMemoryBudget(config.budget_mb)

    def waits(self, runs: list[ReplayRun]) -> list[float]:
        pending = deque(sorted(runs, key=lambda r: r.arrival))
        queue: deque[ReplayRun] = deque()
        running: list[tuple[float, int]] = []  # (ends at, memory) heap
        in_use = 0
        now = 0.0
        waits: list[float] = []
        while pending or queue:
            while pending and pending[0].arrival <= now:
                queue.append(pending.popleft())
            while running and running[0][0] <= now:
                _, memory = heapq.heappop(running)
                in_use -= memory
            if queue and len(running) < self.config.slots and self.budget.admits(
                queue[0].memory_mb, in_use, len(running)
            ):
                run = queue.popleft()
                waits.append(now - run.arrival)
                heapq.heappush(running, (now + run.duration, run.memory_mb))
                in_use += run.memory_mb
                continue
            next_times = []
            if pending:
                next_times.append(pending[0].arrival)
            if running:
                next_times.append(running[0][0])
            if not next_times:
                break
            now = max(now, min(next_times))
        return waits

    def result(self, runs: list[ReplayRun], target_seconds: float) -> ReplayResult:
        waits = self.waits(runs)
        within = sum(1 for w in waits if w <= target_seconds) / len(waits) if waits else None
        return ReplayResult(config=self.config, wait=Spread.of(waits), share_within_target=within)
