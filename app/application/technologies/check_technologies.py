from __future__ import annotations

from app.application.technologies.technology_scan import TechnologyScan
from app.domain.models import CommitCheck, Project, Standard, StandardExecution
from app.domain.standards import FilterSubject, StandardResult, TechnologyFilter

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
            uses = FilterSubject(technologies=detected.names)
            self._end_what_does_not_apply(runs, uses)
            self._add_what_applies_after_all(check, uses)
            ids |= {str(pk) for pk in check.executions.values_list("pk", flat=True)}
        return sorted(ids)

    @staticmethod
    def _asks_for(run: StandardExecution) -> TechnologyFilter:
        source = run.standard_version or run.standard
        return source.filters.technology if source else TechnologyFilter()

    def _matters(self, check: CommitCheck, runs) -> bool:
        """Only a check with a standard that asks for a technology is worth
        listing the repository's files for."""
        return bool(check.left_out_standard_ids) or any(self._asks_for(r).technologies for r in runs)

    def _end_what_does_not_apply(self, runs, uses: FilterSubject) -> None:
        for run in runs:
            wanted = self._asks_for(run)
            if wanted.lets_through(uses):
                continue
            result = StandardResult.does_not_apply(f"This project doesn't use {wanted.spoken}.")
            StandardExecution.objects.filter(pk=run.pk, status=Status.RUNNING).update(
                status=result.status, score=result.score, message=result.message,
            )

    def _add_what_applies_after_all(self, check: CommitCheck, uses: FilterSubject) -> None:
        from app.application.standard_runs import add_to_check

        left_out = Standard.objects.filter(
            pk__in=check.left_out_standard_ids, projects=self._project, enabled=True, draft=False
        )
        joining = [s for s in left_out if s.filters.technology.lets_through(uses)]
        if joining:
            add_to_check(check, joining)
