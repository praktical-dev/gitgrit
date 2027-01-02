from __future__ import annotations

from dataclasses import dataclass

from app.domain.standards.filters.filter_subject import FilterSubject
from app.domain.standards.filters.standard_filter import StandardFilter


@dataclass(frozen=True)
class EventFilter(StandardFilter):
    """The events that run it (push, pull_request…). Unlike the other
    filters, none chosen means no event does: it then runs only when someone,
    or its schedule, asks."""

    events: tuple[str, ...] = ()

    def lets_through(self, subject: FilterSubject) -> bool:
        return subject.event is None or subject.event in self.events
