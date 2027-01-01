from __future__ import annotations

import heapq
from collections import deque

from app.domain.runtimes.cluster_config import ClusterConfig
from app.domain.runtimes.queue_config import QueueConfig
from app.domain.runtimes.replay_result import ReplayResult
from app.domain.runtimes.replay_run import ReplayRun
from app.domain.runtimes.spread import Spread
from app.domain.runtimes.wait_shares import WaitShares
from app.domain.sandbox_runs.sandbox_memory_budget import SandboxMemoryBudget


class QueueReplay:
    """What-if: the period's real runs, queued when they were and running as
    long as they did, through a queue with ``config``'s slots and memory
    budget: one machine (``QueueConfig``), or several sharing the queue
    (``ClusterConfig``). First in, first out: a run that fits nowhere holds
    the ones behind it, the way workers take jobs; it goes to the machine
    with the most budget free. It is an estimate: it assumes each run takes
    as long as it did, so on a host that is short of CPU, more runs at once
    would each run slower than this shows."""

    def __init__(self, config: QueueConfig | ClusterConfig) -> None:
        self.config = config
        self.machines = config.machines if isinstance(config, ClusterConfig) else (config,)
        self.budgets = [SandboxMemoryBudget(m.budget_mb) for m in self.machines]

    def schedule(self, runs: list[ReplayRun]) -> list[tuple[float, int]]:
        """(wait, machine index) for each run, in order of arrival."""
        pending = deque(sorted(runs, key=lambda r: r.arrival))
        queue: deque[ReplayRun] = deque()
        running: list[list[tuple[float, int]]] = [[] for _ in self.machines]  # (ends at, memory) heaps
        in_use = [0] * len(self.machines)
        now = 0.0
        placed: list[tuple[float, int]] = []
        while pending or queue:
            while pending and pending[0].arrival <= now:
                queue.append(pending.popleft())
            for index, heap in enumerate(running):
                while heap and heap[0][0] <= now:
                    _, memory = heapq.heappop(heap)
                    in_use[index] -= memory
            if queue:
                run = queue[0]
                fits = [
                    index for index, machine in enumerate(self.machines)
                    if len(running[index]) < machine.slots
                    and self.budgets[index].admits(run.memory_mb, in_use[index], len(running[index]))
                ]
                if fits:
                    index = max(fits, key=lambda i: (self.machines[i].budget_mb - in_use[i], -i))
                    queue.popleft()
                    placed.append((now - run.arrival, index))
                    heapq.heappush(running[index], (now + run.duration, run.memory_mb))
                    in_use[index] += run.memory_mb
                    continue
            next_times = [pending[0].arrival] if pending else []
            next_times += [heap[0][0] for heap in running if heap]
            if not next_times:
                break
            now = max(now, min(next_times))
        return placed

    def waits(self, runs: list[ReplayRun]) -> list[float]:
        return [wait for wait, _ in self.schedule(runs)]

    def result(self, runs: list[ReplayRun], target_seconds: float) -> ReplayResult:
        waits = self.waits(runs)
        return ReplayResult(config=self.config, wait=Spread.of(waits), shares=WaitShares.of(waits, target_seconds))
