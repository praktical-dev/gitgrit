from __future__ import annotations

from dataclasses import dataclass, field

from app.domain.standards.code import StandardCode
from app.domain.standards.filters import StandardFilters
from app.domain.standards.standard_references import StandardReferences
from app.domain.standards.standard_test_case import StandardTestCase


@dataclass(frozen=True)
class StandardDefinition:
    """A standard as its author writes it (rule 1), whether it comes from the
    editor, the API or the marketplace library."""

    name: str
    code: StandardCode
    filters: StandardFilters = field(default_factory=StandardFilters)
    test_cases: tuple[StandardTestCase, ...] = ()
    references: StandardReferences = field(default_factory=StandardReferences)

    def check(self) -> None:
        """Raises ``InvalidStandard`` on the first rule it breaks."""
        self.code.check()
        self.filters.check()

    @classmethod
    def of(cls, standard) -> StandardDefinition:
        """Of anything that stores one: a workspace's standard, a version of
        it, a marketplace standard or a file of the library."""
        return cls(
            name=getattr(standard, "name", ""),
            code=StandardCode(standard.code),
            filters=StandardFilters.from_criteria(standard.criteria),
            test_cases=tuple(StandardTestCase.from_dict(c) for c in standard.test_cases or ()),
            references=StandardReferences(tuple(standard.references or ())),
        )
