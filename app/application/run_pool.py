"""Runs one job's standards, several at once (``settings.SANDBOX["RUNS_PER_JOB"]``).

Each run still waits for its memory limit to fit in the worker's budget
(``SandboxMemoryGate``) before its sandbox starts, so the pool decides how many
runs are in flight and the gate decides how many sandboxes are."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Iterable, TypeVar

from django.db import connections

T = TypeVar("T")


class RunPool:
    def __init__(self, size: int) -> None:
        self.size = max(1, size)

    def run(self, items: Iterable[T], work: Callable[[T], object]) -> None:
        """Do ``work`` on every item. With a pool of one, or one item, in
        order on this thread. Otherwise on up to ``size`` threads, each with
        its own database connection, closed when it is done. Every item is
        worked on even when one fails; the first failure is raised after."""
        items = list(items)
        if self.size == 1 or len(items) <= 1:
            for item in items:
                work(item)
            return

        def on_thread(item: T) -> None:
            try:
                work(item)
            finally:
                connections.close_all()  # this thread's connections only

        with ThreadPoolExecutor(max_workers=min(self.size, len(items)), thread_name_prefix="gitgrit-run") as pool:
            futures = [pool.submit(on_thread, item) for item in items]
        errors = [f.exception() for f in futures if f.exception() is not None]
        if errors:
            raise errors[0]
