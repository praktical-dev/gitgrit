from __future__ import annotations

from enum import StrEnum

from app.domain.compliance.control_result import ControlResult


class ReportSelection(StrEnum):
    """Which results a report lists (rule 5)."""

    ALL = "all"
    ATTENTION = "attention"

    @classmethod
    def parse(cls, text: str | None) -> ReportSelection:
        """The selection a request names; anything else lists everything."""
        return cls(text) if text in set(cls) else cls.ALL

    @property
    def label(self) -> str:
        return {ReportSelection.ALL: "All results", ReportSelection.ATTENTION: "Needs attention"}[self]

    def includes(self, control: ControlResult) -> bool:
        return self is ReportSelection.ALL or control.is_exception
