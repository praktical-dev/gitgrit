from __future__ import annotations

from abc import ABC, abstractmethod

from app.domain.standards.filters.filter_subject import FilterSubject


class StandardFilter(ABC):
    """One question about a project or a change."""

    @abstractmethod
    def lets_through(self, subject: FilterSubject) -> bool: ...

    def check(self) -> None:
        """Raises ``InvalidStandard`` when the filter itself makes no sense."""
