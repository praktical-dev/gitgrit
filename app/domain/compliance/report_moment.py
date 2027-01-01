from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class ReportMoment:
    """When a report reads results (rule 8): now, or the end of a past day
    in the reader's time zone. ``day`` is None for now."""

    at: datetime
    day: date | None = None

    @classmethod
    def now(cls, now: datetime) -> ReportMoment:
        return cls(now)

    @classmethod
    def parse(
        cls, text: str | None, zone: str, now: datetime, history_days: int | None = None
    ) -> ReportMoment:
        """The moment the day ``text`` (``2026-12-01``) names. Today, a day
        to come and anything unreadable mean now; a day from before the
        workspace's history (``history_days``) means its first full day."""
        tz = ZoneInfo(zone or "UTC")
        try:
            day = date.fromisoformat(text or "")
        except ValueError:
            return cls.now(now)
        if day >= now.astimezone(tz).date():
            return cls.now(now)
        earliest = cls.earliest_day(zone, now, history_days)
        if earliest and day < earliest:
            day = earliest
        next_day = datetime.combine(day + timedelta(days=1), time.min, tzinfo=tz)
        return cls(next_day - timedelta(seconds=1), day)

    @staticmethod
    def today(zone: str, now: datetime) -> date:
        return now.astimezone(ZoneInfo(zone or "UTC")).date()

    @staticmethod
    def earliest_day(zone: str, now: datetime, history_days: int | None) -> date | None:
        """The first day whose results the workspace still has; None when it
        keeps everything."""
        if history_days is None:
            return None
        return now.astimezone(ZoneInfo(zone or "UTC")).date() - timedelta(days=history_days)

    @property
    def is_past(self) -> bool:
        return self.day is not None
