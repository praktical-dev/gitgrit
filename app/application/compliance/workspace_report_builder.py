from __future__ import annotations

from datetime import datetime

from django.db.models import Prefetch
from django.utils import timezone

from app.application.compliance.evidence_content import EvidenceContent
from app.application.compliance.project_content import ProjectContent
from app.application.compliance.report_scope import ReportScope
from app.application.standard_results import results_at
from app.domain.compliance import ControlResult, ReportCell, ReportMoment, ReportSelection, WorkspaceReport
from app.domain.evidence import EvidenceSummary
from app.domain.importance import Importance
from app.domain.models import Evidence, Project, ProjectStandard, Report, Standard, StandardExecution


class WorkspaceReportBuilder:
    """Builds a workspace report: every standard in its scope on every
    project in it, as of a moment (rules 6 to 8)."""

    def build(
        self,
        report: Report,
        moment: ReportMoment,
        generated_by: str = "",
        selection: ReportSelection = ReportSelection.ALL,
        with_evidence: bool = True,
        now: datetime | None = None,
    ) -> WorkspaceReport:
        scope = ReportScope.of(report)
        now = (now or timezone.now()).replace(microsecond=0)
        projects = [p for p in scope.projects if not moment.is_past or p.created_at <= moment.at]
        return WorkspaceReport(
            name=report.name,
            description=report.description,
            workspace=report.tenant.name,
            scope=self._scope(scope, projects),
            moment=moment,
            generated_at=now,
            generated_by=generated_by,
            cells=tuple(self._cells(scope.standards, projects, moment, with_evidence)),
            selection=selection,
            with_evidence=with_evidence,
            history_days=report.tenant.history_days,
        )

    @staticmethod
    def _scope(scope: ReportScope, projects) -> dict:
        return {
            "labels": [label.name for label in scope.labels],
            "all_projects": scope.all_projects,
            "stacks": [stack.name for stack in scope.stacks],
            "standards": [
                {
                    "id": str(s.pk),
                    "name": s.name,
                    "description": s.description,
                    "labels": sorted(label.name for label in s.labels.all()),
                }
                for s in scope.standards
            ],
            "projects": [ProjectContent.of(p) for p in projects],
            # In the scope today, but not in GitGrit yet on the day it is as of.
            "projects_added_later": len(scope.projects) - len(projects),
        }

    def _cells(self, standards, projects, moment: ReportMoment, with_evidence: bool):
        attachments = {
            (a.project_id, a.standard_id): a
            for a in ProjectStandard.objects.filter(project__in=projects, standard__in=standards)
        }
        # Now, only what is attached counts; what was attached on a past day
        # is not recorded, but a result saved by then says it was checked.
        latest = results_at(projects, standards, moment.at)
        # Evidence texts are only read when the report carries them.
        evidence = Evidence.objects.order_by("ordinal")
        runs = {
            run.pk: run
            for run in StandardExecution.objects.filter(pk__in=latest.values())
            .defer("logs", "details", "examined")
            .select_related("standard_version", "commit_check")
            .prefetch_related(
                Prefetch("evidence", queryset=evidence if with_evidence else evidence.only("execution_id", "state"))
            )
        }
        for standard in standards:
            for project in projects:
                pair = (project.pk, standard.pk)
                attachment = attachments.get(pair)
                if attachment and moment.is_past and attachment.created_at > moment.at:
                    attachment = None
                run = runs.get(latest.get(pair)) if attachment or moment.is_past else None
                control = self._control(project, standard, attachment, run)
                items = [EvidenceContent.of(e) for e in run.evidence.all()] if run and with_evidence else []
                yield ReportCell(str(project.pk), control, items)

    @staticmethod
    def _control(project: Project, standard: Standard, attachment, run) -> ControlResult:
        if run is None:
            return ControlResult(
                standard_id=str(standard.pk), standard_name=standard.name,
                importance=Importance(attachment.importance) if attachment else None,
                status=None, score=None, message="", ran_at=None, revision="", standard_version=None,
                evidence=EvidenceSummary(), applies=project.takes(standard), attached=attachment is not None,
            )
        check = run.commit_check
        return ControlResult(
            standard_id=str(standard.pk),
            standard_name=standard.name,
            importance=Importance(run.importance),
            status=run.status,
            score=run.score,
            message=run.message,
            ran_at=run.created_at,
            revision=(check.commit_sha if check and check.commit_sha else "") or run.ref,
            standard_version=run.standard_version.version if run.standard_version else None,
            evidence=run.evidence_summary,
            execution_id=str(run.pk),
        )
