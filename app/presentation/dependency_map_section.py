"""Workspace settings, Dependency map: the setting as a form, the next time
it runs, and every project's last guess (raw rows) under it."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.application.dependency_map import DependencyMapStatus, MapModel
from app.domain import schedules
from app.domain.dependency_map import MapSchedulePreset


@dataclass(frozen=True)
class DependencyMapSection:
    status: DependencyMapStatus
    model_options: tuple
    is_admin: bool
    error: str = ""

    @classmethod
    def of(cls, tenant, is_admin: bool, error: str = "") -> DependencyMapSection:
        return cls(DependencyMapStatus.of(tenant), tuple(MapModel.options(tenant)), is_admin, error)

    @property
    def presets(self) -> tuple[MapSchedulePreset, ...]:
        return MapSchedulePreset.all()

    @property
    def preset(self) -> str:
        """The preset the schedule is, or "custom"."""
        found = MapSchedulePreset.of_cron(self.status.schedule)
        return found.name if found else "custom"

    @property
    def schedule_text(self) -> str:
        """The schedule in words, with its zone."""
        try:
            cron = schedules.CronSchedule(self.status.schedule, self.status.time_zone or "UTC")
        except schedules.InvalidSchedule:
            return self.status.schedule
        return f"{schedules.CronDescription(cron).text} ({cron.time_zone})"

    @property
    def next_run_text(self) -> str:
        """The next time in the schedule's own zone, e.g. "Sun 20 Dec, 03:00"."""
        return _in_zone(self.status.next_run_at, self.status.time_zone)

    @property
    def model_in_options(self) -> bool:
        return any(o.key == self.status.model_key for o in self.model_options)

    @property
    def guessed(self) -> int:
        return sum(1 for g in self.status.projects if g.guessed_at)


def _in_zone(moment: datetime | None, zone: str) -> str:
    if moment is None:
        return ""
    try:
        return moment.astimezone(schedules.CronSchedule("0 0 * * *", zone or "UTC").zone).strftime("%a %-d %b, %H:%M")
    except schedules.InvalidSchedule:
        return moment.strftime("%a %-d %b, %H:%M UTC")
