from __future__ import annotations

from dataclasses import dataclass

from app.application.compliance.report_scope import ReportScope
from app.domain.models import ProjectStandard


@dataclass(frozen=True)
class ReportCoverage:
    """What a scope would check, before any result is read: how many checks
    it makes, and which of them nothing runs (rule 7)."""

    scope: ReportScope
    checks: int
    # (standard, its projects it is not attached to), by standard.
    not_checked: tuple[tuple[object, tuple], ...]

    @classmethod
    def of(cls, scope: ReportScope) -> ReportCoverage:
        attached = set(
            ProjectStandard.objects.filter(
                project__in=scope.projects, standard__in=scope.standards
            ).values_list("standard_id", "project_id")
        )
        checks, not_checked = 0, []
        for standard in scope.standards:
            expected = [p for p in scope.projects if p.takes(standard)]
            checks += len(expected)
            missing = tuple(p for p in expected if (standard.pk, p.pk) not in attached)
            if missing:
                not_checked.append((standard, missing))
        return cls(scope, checks, tuple(not_checked))

    @property
    def not_checked_count(self) -> int:
        return sum(len(projects) for _, projects in self.not_checked)
