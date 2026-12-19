from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from app.domain.runtimes.worker_settings import WorkerSettings


@dataclass(frozen=True)
class WorkerRecord:
    """A worker process as the registry knows it. It is online while it
    keeps reporting; stopped when it said so on a clean shutdown; offline
    when it went quiet (killed, its machine gone, or wedged)."""

    id: str
    hostname: str
    machine: str
    started_at: datetime
    last_seen: datetime
    stopped_at: datetime | None
    settings: WorkerSettings
    pid: int | None = None

    def status(self, now: datetime, offline_after: timedelta) -> str:
        if self.stopped_at is not None:
            return "stopped"
        return "online" if now - self.last_seen <= offline_after else "offline"

    def online(self, now: datetime, offline_after: timedelta) -> bool:
        return self.status(now, offline_after) == "online"

    def ended_at(self, offline_after: timedelta) -> datetime:
        """When it stopped working: its clean stop, or its last report."""
        return self.stopped_at or self.last_seen

    def alive_at(self, moment: datetime, offline_after: timedelta) -> bool:
        if moment < self.started_at:
            return False
        end = self.stopped_at or (self.last_seen + offline_after)
        return moment <= end
