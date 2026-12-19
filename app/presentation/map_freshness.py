"""How fresh a dependency map is, shown wherever the map is: when its newest
guess was made, the commit and model it used, and when the schedule next
looks again."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.application.dependency_map import DependencyMapStatus


@dataclass(frozen=True)
class MapFreshness:
    guessed_at: datetime | None
    project: str
    commit: str
    model: str
    enabled: bool
    next_run_at: datetime | None
    time_zone: str

    @classmethod
    def of(cls, tenant, projects=None) -> MapFreshness:
        status = DependencyMapStatus.of(tenant, projects)
        latest = status.latest
        return cls(
            guessed_at=latest.guessed_at if latest else None,
            project=latest.project if latest else "",
            commit=latest.commit[:7] if latest else "",
            model=latest.model if latest else "",
            enabled=status.enabled,
            next_run_at=status.next_run_at,
            time_zone=status.time_zone,
        )
