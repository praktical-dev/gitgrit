from __future__ import annotations

from dataclasses import dataclass, field

from app.presentation.compliance.report_grid_cell import ReportGridCell
from app.presentation.compliance.report_row import ReportRow


@dataclass
class StandardSection:
    """One standard in a workspace report: how it came out on every project
    (the grid's line), and the results listed for it."""

    id: str
    name: str
    description: str
    labels: list[str]
    grid: list[ReportGridCell] = field(default_factory=list)
    rows: list[ReportRow] = field(default_factory=list)
    # Projects with no result to open, by name, with the reason once.
    not_checked: list[str] = field(default_factory=list)
    not_run: list[str] = field(default_factory=list)
    does_not_apply: list[str] = field(default_factory=list)
    met: int = 0
    expected: int = 0

    @property
    def anchor(self) -> str:
        return f"standard-{self.id}"

    @property
    def is_met(self) -> bool:
        return self.expected > 0 and self.met == self.expected

    @property
    def listed(self) -> bool:
        return bool(self.rows or self.not_checked or self.not_run or self.does_not_apply)
