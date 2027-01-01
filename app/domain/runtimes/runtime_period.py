from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class RuntimePeriod:
    """The period a runtime dashboard shows (the last 24 hours, 7 days or 30
    days) and how wide each bar of its charts is, so a chart keeps about a
    hundred bars whatever the period."""

    key: str
    label: str
    span: timedelta
    bucket: timedelta

    CHOICES = ("24h", "7d", "30d")

    @classmethod
    def parse(cls, key: str | None) -> "RuntimePeriod":
        return {
            "24h": cls("24h", "Last 24 hours", timedelta(hours=24), timedelta(minutes=15)),
            "7d": cls("7d", "Last 7 days", timedelta(days=7), timedelta(hours=2)),
            "30d": cls("30d", "Last 30 days", timedelta(days=30), timedelta(hours=6)),
        }.get(key or "", None) or cls.parse("7d")

    def start(self, now: datetime) -> datetime:
        return now - self.span

    def buckets(self, now: datetime) -> list[datetime]:
        """The bars' start times, oldest first, aligned to the bucket width."""
        width = self.bucket.total_seconds()
        first = datetime.fromtimestamp((self.start(now).timestamp() // width) * width, tz=now.tzinfo)
        starts, at = [], first
        while at < now:
            starts.append(at)
            at += self.bucket
        return starts

    def bucket_of(self, moment: datetime, now: datetime) -> datetime:
        width = self.bucket.total_seconds()
        return datetime.fromtimestamp((moment.timestamp() // width) * width, tz=now.tzinfo)
