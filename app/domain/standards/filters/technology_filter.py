from __future__ import annotations

from dataclasses import dataclass

from app.domain.standards.filters.filter_subject import FilterSubject
from app.domain.standards.filters.standard_filter import StandardFilter
from app.domain.standards.invalid_standard import InvalidStandard
from app.domain.technologies import Technology


@dataclass(frozen=True)
class TechnologyFilter(StandardFilter):
    """The technologies it is for; the project must use one of them
    (``app.domain.technologies``)."""

    technologies: tuple[str, ...] = ()

    def lets_through(self, subject: FilterSubject) -> bool:
        if not self.technologies or subject.technologies is None:
            return True
        return bool(set(self.technologies) & set(subject.technologies))

    def check(self) -> None:
        for name in self.technologies:
            if name not in set(Technology):
                raise InvalidStandard(f"“{name}” isn't a technology GitGrit knows. Known: {', '.join(Technology)}")

    @property
    def why_not(self) -> str:
        return f"This project doesn't use {' or '.join(self.technologies)}."
