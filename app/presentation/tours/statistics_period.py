from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class StatisticsPeriod:
    """How far back the tour statistics go: the tours started since."""

    key: str
    label: str
    days: int

    @classmethod
    def every(cls) -> tuple[StatisticsPeriod, ...]:
        return (
            cls("30d", "Last 30 days", 30),
            cls("90d", "Last 90 days", 90),
            cls("365d", "Last 12 months", 365),
        )

    @classmethod
    def parse(cls, key: str | None) -> StatisticsPeriod:
        return next((period for period in cls.every() if period.key == key), cls.every()[0])

    def start(self, now: datetime) -> datetime:
        return now - timedelta(days=self.days)
