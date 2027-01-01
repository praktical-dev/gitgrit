from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


@dataclass(frozen=True)
class SyncPolicy:
    """How often a project's delivery data is read from its Git platform.

    Pages never read the platform: they show what the last sync stored.

    Rules:
    1. A scheduled sync runs once every ``interval``, at the project's own
       slot inside it: a stable hash of the project's id (sha256, the same
       on every machine and every run) modulo the interval in minutes. With
       60 minutes a project's slot is a minute of the hour, so projects
       spread over the hour instead of all becoming due at once. Intervals
       count from the Unix epoch, so for any interval that divides a day
       they start on the hour.
    2. A project is due when its latest slot moment (at or before now) is
       after its last sync, or it never synced.
    3. Slots don't move. A sync asked for by hand, or by a deployment event,
       does not shift the slot. A project that synced within half an
       interval before its slot skips that slot, since its data is fresh.
    4. Data older than twice the interval may be stale: a sync was missed.
    5. Asking for a sync by hand is allowed once per ``cooldown``, so a busy
       Refresh button cannot spend the platform's rate limit.
    """

    interval: timedelta = timedelta(minutes=60)
    cooldown: timedelta = timedelta(minutes=5)

    def __post_init__(self):
        if self.interval < timedelta(minutes=1) or self.cooldown < timedelta(0):
            raise ValueError("A sync interval must be at least a minute and a cooldown not negative.")

    @property
    def minutes(self) -> int:
        return max(1, int(self.interval.total_seconds() // 60))

    def slot(self, project_id) -> int:
        """The project's minute inside the interval (rule 1)."""
        digest = hashlib.sha256(str(project_id).encode()).hexdigest()
        return int(digest, 16) % self.minutes

    def slot_moment(self, project_id, now: datetime) -> datetime:
        """The project's latest slot moment at or before ``now``."""
        span = timedelta(minutes=self.minutes)
        start = EPOCH + span * ((now - EPOCH) // span)
        moment = start + timedelta(minutes=self.slot(project_id))
        return moment if moment <= now else moment - span

    def next_slot(self, project_id, now: datetime) -> datetime:
        """The project's first slot moment after ``now``."""
        return self.slot_moment(project_id, now) + timedelta(minutes=self.minutes)

    def is_due(self, project_id, synced_at: datetime | None, now: datetime) -> bool:
        """The scheduled sync should run (rules 2 and 3)."""
        if synced_at is None:
            return True
        return synced_at < self.slot_moment(project_id, now) - self.interval / 2

    def is_stale(self, synced_at: datetime | None, now: datetime) -> bool:
        """The data may be stale (rule 4)."""
        return synced_at is not None and now - synced_at > 2 * self.interval

    def spread(self, project_ids) -> list[int]:
        """How many projects have each minute of the interval as their slot."""
        counts = [0] * self.minutes
        for project_id in project_ids:
            counts[self.slot(project_id)] += 1
        return counts

    def may_refresh(self, synced_at: datetime | None, now: datetime) -> bool:
        """A sync asked for by hand may run now."""
        return synced_at is None or now - synced_at >= self.cooldown

    def next_refresh(self, synced_at: datetime) -> datetime:
        """When asking by hand is allowed again."""
        return synced_at + self.cooldown
