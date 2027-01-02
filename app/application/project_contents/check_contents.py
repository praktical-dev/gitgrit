from __future__ import annotations

from app.application.project_contents.contents_scan import ContentsScan
from app.domain.models import CommitCheck, Project, Standard, StandardExecution
from app.domain.standards import FilterSubject, StandardFilters, StandardResult

Status = StandardExecution.Status


class CheckContents:
    """Holds the checks of a job to what their commits hold, before any
    sandbox starts: a run whose standard is not for the project ends at once
    as "does not apply", and the standards left out when the check was queued
    join it when they turn out to be for the project."""

    def __init__(self, project: Project, scan: ContentsScan):
        self._project = project
        self._scan = scan

    def settle(self, execution_ids) -> list[str]:
        """The job's executions: the ones given and those that joined."""
        ids = {str(i) for i in execution_ids}
        for check in CommitCheck.objects.filter(
            project=self._project, executions__in=ids
        ).distinct():
            runs = list(
                check.executions.filter(status=Status.RUNNING).select_related("standard", "standard_version")
            )
            left_out = list(Standard.objects.filter(
                pk__in=check.left_out_standard_ids, projects=self._project, enabled=True, draft=False
            ))
            if not runs and not left_out:
                continue
            asked = [self._filters_of(run) for run in runs] + [s.filters for s in left_out]
            subject = self._scan.at(
                check.commit_sha or check.branch, check.branch, check.committed_at,
                technologies=any(filters.technology.technologies for filters in asked),
            )
            self._end_what_is_not_for_it(runs, subject)
            self._add_what_is_for_it_after_all(check, left_out, subject)
            ids |= {str(pk) for pk in check.executions.values_list("pk", flat=True)}
        return sorted(ids)

    @staticmethod
    def _filters_of(run: StandardExecution) -> StandardFilters:
        source = run.standard_version or run.standard
        return source.filters if source else StandardFilters()

    def _end_what_is_not_for_it(self, runs, subject: FilterSubject) -> None:
        for run in runs:
            why_not = self._filters_of(run).why_not_for_project(subject)
            if not why_not:
                continue
            result = StandardResult.does_not_apply(why_not)
            StandardExecution.objects.filter(pk=run.pk, status=Status.RUNNING).update(
                status=result.status, score=result.score, message=result.message,
            )

    @staticmethod
    def _add_what_is_for_it_after_all(check: CommitCheck, left_out, subject: FilterSubject) -> None:
        from app.application.standard_runs import add_to_check

        joining = [s for s in left_out if s.filters.are_for_project(subject)]
        if joining:
            add_to_check(check, joining)
