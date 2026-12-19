"""The time span a chart bar covers, for its tooltip."""

from __future__ import annotations

from datetime import datetime, timedelta

from django.utils import timezone


def span_text(start: datetime, width: timedelta) -> str:
    start = timezone.localtime(start)
    end = start + width
    if width >= timedelta(days=1):
        return f"{start:%b %-d}"
    if start.date() == end.date():
        return f"{start:%b %-d, %H:%M}–{end:%H:%M}"
    return f"{start:%b %-d, %H:%M}–{end:%b %-d, %H:%M}"
