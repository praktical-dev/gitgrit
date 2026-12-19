from __future__ import annotations

from dataclasses import dataclass

from app.application.delivery.delivery_sync_schedule import DeliverySyncSchedule
from app.models import Platform, Project


@dataclass(frozen=True)
class DeliverySyncSpread:
    """How many Git projects sync at each minute of the sync interval
    (``SyncPolicy.slot``), across every workspace: an uneven spread shows as
    a tall bar, many syncs at once."""

    counts: tuple[int, ...]

    @classmethod
    def now(cls) -> DeliverySyncSpread:
        ids = Project.objects.exclude(platform=Platform.ARTIFACT).values_list("pk", flat=True)
        return cls(tuple(DeliverySyncSchedule.policy().spread(ids)))

    @property
    def projects(self) -> int:
        return sum(self.counts)

    @property
    def minutes(self) -> int:
        return len(self.counts)

    @property
    def busiest(self) -> int:
        return max(self.counts, default=0)

    @property
    def even(self) -> float:
        """Projects per minute if they were spread perfectly."""
        return self.projects / self.minutes if self.minutes else 0.0
