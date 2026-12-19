"""How current delivery data is, said wherever it shows: "as of 14:07, 23
min ago", a mark when it may be stale (older than twice the sync interval,
``SyncPolicy.is_stale``), and for one project the minute it syncs at."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from django.utils import timezone

from app.application.delivery import DeliverySyncSchedule
from app.domain.delivery import SyncPolicy


@dataclass(frozen=True)
class DeliveryFreshness:
    as_of: datetime | None
    now: datetime
    policy: SyncPolicy
    project_id: object = None
    stale_projects: int = 0

    @classmethod
    def of_project(cls, project, synced_at, now=None) -> DeliveryFreshness:
        return cls(synced_at, now or timezone.now(), DeliverySyncSchedule.policy(), project.pk)

    @classmethod
    def of_projects(cls, synced: list, now=None) -> DeliveryFreshness:
        """The oldest of these sync times: the dashboard's numbers are as
        old as their oldest part. ``synced`` holds each synced project's
        last sync time."""
        now = now or timezone.now()
        policy = DeliverySyncSchedule.policy()
        times = [t for t in synced if t is not None]
        return cls(
            min(times) if times else None, now, policy,
            stale_projects=sum(1 for t in times if policy.is_stale(t, now)),
        )

    @property
    def minutes_ago(self) -> int | None:
        return None if self.as_of is None else max(0, int((self.now - self.as_of).total_seconds() // 60))

    @property
    def ago_text(self) -> str:
        minutes = self.minutes_ago
        if minutes is None:
            return ""
        if minutes < 120:
            return f"{minutes} min ago"
        hours = minutes // 60
        return f"{hours} h ago" if hours < 48 else f"{hours // 24} days ago"

    @property
    def stale(self) -> bool:
        return self.policy.is_stale(self.as_of, self.now)

    @property
    def interval_minutes(self) -> int:
        return self.policy.minutes

    @property
    def slot_text(self) -> str:
        """When this project syncs: "syncs hourly at :07"; for an interval
        that divides the hour, each of its minutes."""
        if self.project_id is None:
            return ""
        minutes = self.policy.minutes
        slot = self.policy.slot(self.project_id)
        if minutes == 60:
            return f"syncs hourly at :{slot:02d}"
        if 60 % minutes == 0:
            marks = ", ".join(f":{m:02d}" for m in range(slot, 60, minutes))
            return f"syncs every {minutes} min, at {marks}"
        return f"syncs every {minutes} min"

    @property
    def next_sync(self) -> datetime | None:
        return None if self.project_id is None else self.policy.next_slot(self.project_id, self.now)
