from __future__ import annotations

from dataclasses import dataclass, field, replace

from app.domain.standards.filters.branch_filter import BranchFilter
from app.domain.standards.filters.event_filter import EventFilter
from app.domain.standards.filters.filter_subject import FilterSubject
from app.domain.standards.filters.language_filter import LanguageFilter
from app.domain.standards.filters.standard_filter import StandardFilter
from app.domain.standards.filters.technology_filter import TechnologyFilter


@dataclass(frozen=True)
class StandardFilters:
    """A standard's filters together: all must let a project and its change
    through. Stored as the standard's ``criteria``."""

    event: EventFilter = field(default_factory=EventFilter)
    branch: BranchFilter = field(default_factory=BranchFilter)
    language: LanguageFilter = field(default_factory=LanguageFilter)
    technology: TechnologyFilter = field(default_factory=TechnologyFilter)

    @property
    def all(self) -> tuple[StandardFilter, ...]:
        return (self.event, self.branch, self.language, self.technology)

    def let_through(self, subject: FilterSubject) -> bool:
        return all(f.lets_through(subject) for f in self.all)

    def are_for_project(self, subject: FilterSubject) -> bool:
        """Whether the standard is for the project at all, whatever the
        change."""
        return self.language.lets_through(subject) and self.technology.lets_through(subject)

    def why_not_for_project(self, subject: FilterSubject) -> str:
        """The reason, as its result says it; empty when it is for it."""
        return next((f.why_not for f in (self.language, self.technology) if not f.lets_through(subject)), "")

    def only_miss_the_project(self, subject: FilterSubject) -> bool:
        """It would run on this change, if only it were for the project.
        Worth another look: the change may bring in what is missing."""
        return not self.are_for_project(subject) and self.let_through(
            replace(subject, languages=None, technologies=None)
        )

    def check(self) -> None:
        for one in self.all:
            one.check()

    @classmethod
    def of(cls, events=(), ref: str = "", languages=(), technologies=()) -> StandardFilters:
        return cls(
            EventFilter(tuple(events or ())),
            BranchFilter((ref or "").strip()),
            LanguageFilter(tuple(languages or ())),
            TechnologyFilter(tuple(technologies or ())),
        )

    @classmethod
    def from_criteria(cls, criteria: dict | None) -> StandardFilters:
        criteria = criteria or {}
        return cls.of(
            criteria.get("events"), criteria.get("ref"), criteria.get("languages"), criteria.get("technologies")
        )

    def to_criteria(self) -> dict:
        criteria = {
            "events": list(self.event.events),
            "ref": self.branch.pattern,
            "languages": list(self.language.languages),
        }
        if self.technology.technologies:
            criteria["technologies"] = list(self.technology.technologies)
        return criteria
