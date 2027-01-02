from __future__ import annotations

from app.application.technologies.technology_scan import TechnologyScan
from app.domain.models import CommitCheck, Project, Standard, StandardExecution
from app.domain.standard_criteria import technology_matches

Status = StandardExecution.Status


class CheckTechnologies:
    """Holds the checks of a job to what their commits use, before any
    sandbox starts: a run whose technologies are not there ends at once as
    "does not apply", and the standards left out when the check was queued
    join it when their technologies turn out to be there."""

    def __init__(self, project: Project, scan: TechnologyScan):
        self._project = project
        self._scan = scan

    def settle(self, execution_ids) -> list[str]:
        """The job's executions: the ones given and those that joined."""
        ids = {str(i) for i in execution_ids}
        for check in CommitCheck.objects.filter(
            project=self._project, executions__in=ids
        ).distinct():
            runs = check.executions.filter(status=Status.RUNNING).select_related("standard", "standard_version")
            if not self._matters(check, runs):
                continue
            detected = self._scan.at(check.commit_sha or check.branch)
            if detected is None:
                continue
            self._scan.remember(detected, check.branch, check.committed_at)
            self._end_what_does_not_apply(runs, detected.names)
            self._add_what_applies_after_all(check, detected.names)
            ids |= {str(pk) for pk in check.executions.values_list("pk", flat=True)}
        return sorted(ids)

    @staticmethod
    def _criteria(run: StandardExecution) -> dict:
        source = run.standard_version or run.standard
        return (source.criteria if source else None) or {}

    def _matters(self, check: CommitCheck, runs) -> bool:
        """Only a check with a standard that asks for a technology is worth
        listing the repository's files for."""
        return bool(check.left_out_standard_ids) or any(self._criteria(r).get("technologies") for r in runs)

    def _end_what_does_not_apply(self, runs, names: list[str]) -> None:
        for run in runs:
            wanted = self._criteria(run).get("technologies")
            if technology_matches(wanted, names):
                continue
            StandardExecution.objects.filter(pk=run.pk, status=Status.RUNNING).update(
                status=Status.SKIPPED, score=0, message=f"This project doesn't use {' or '.join(wanted)}.",
            )

    def _add_what_applies_after_all(self, check: CommitCheck, names: list[str]) -> None:
        from app.application.standard_runs import add_to_check

        left_out = Standard.objects.filter(
            pk__in=check.left_out_standard_ids, projects=self._project, enabled=True, draft=False
        )
        joining = [s for s in left_out if technology_matches((s.criteria or {}).get("technologies"), names)]
        if joining:
            add_to_check(check, joining)
