from __future__ import annotations

from dataclasses import dataclass

from app.domain.standards.filters.filter_subject import FilterSubject
from app.domain.standards.filters.standard_filter import StandardFilter


@dataclass(frozen=True)
class LanguageFilter(StandardFilter):
    """The languages it is for; the project must use one of them. Upper and
    lower case are the same."""

    languages: tuple[str, ...] = ()

    def lets_through(self, subject: FilterSubject) -> bool:
        if not self.languages or subject.languages is None:
            return True
        used = {language.lower() for language in subject.languages}
        return any(language.lower() in used for language in self.languages)

    @property
    def why_not(self) -> str:
        return f"This project has no {' or '.join(self.languages)} code."
