from __future__ import annotations

from dataclasses import dataclass

# Rule 1: daily at 03:00 in the schedule's time zone.
DEFAULT_SCHEDULE = "0 3 * * *"


@dataclass(frozen=True)
class MapSchedulePreset:
    """A schedule offered by name; anything else is a custom cron."""

    name: str
    label: str
    cron: str

    @classmethod
    def all(cls) -> tuple[MapSchedulePreset, ...]:
        return (
            cls("daily", "Every day at 03:00", DEFAULT_SCHEDULE),
            cls("weekly", "Every Monday at 03:00", "0 3 * * 1"),
            cls("hourly", "Every hour", "0 * * * *"),
        )

    @classmethod
    def named(cls, name: str) -> MapSchedulePreset | None:
        return next((p for p in cls.all() if p.name == name), None)

    @classmethod
    def of_cron(cls, cron: str) -> MapSchedulePreset | None:
        """The preset this cron is, or None when it is a custom one."""
        normal = " ".join(str(cron or "").split())
        return next((p for p in cls.all() if p.cron == normal), None)
