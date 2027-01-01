from __future__ import annotations

from dataclasses import dataclass

from app.domain.compliance import Conclusion


@dataclass(frozen=True)
class ReportGridCell:
    """One square of a workspace report's grid: how a standard came out on a
    project, linking to its place below when the report lists it."""

    project: str
    conclusion: Conclusion
    anchor: str = ""

    @property
    def symbol(self) -> str:
        return {
            Conclusion.FAILS: "✗",
            Conclusion.CONTESTED: "⚠",
            Conclusion.ERROR: "!",
            Conclusion.NOT_RUN: "○",
            Conclusion.NOT_CHECKED: "○",
            Conclusion.DOES_NOT_APPLY: "–",
        }.get(self.conclusion, "✓")

    @property
    def tone(self) -> str:
        return {
            Conclusion.FAILS: "text-error",
            Conclusion.CONTESTED: "text-error",
            Conclusion.ERROR: "text-warning",
            Conclusion.NOT_RUN: "opacity-70",
            Conclusion.NOT_CHECKED: "opacity-70",
            Conclusion.DOES_NOT_APPLY: "opacity-40",
        }.get(self.conclusion, "text-success")

    @property
    def words(self) -> str:
        """The outcome in the app's words."""
        return {
            Conclusion.FAILS: "Failed",
            Conclusion.HOLDS: "Met",
            Conclusion.HOLDS_UNVERIFIED: "Met, without full evidence",
            Conclusion.CONTESTED: "Evidence contradicted by the files",
            Conclusion.ERROR: "Errored",
        }.get(self.conclusion, self.conclusion.label)
