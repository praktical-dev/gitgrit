from __future__ import annotations

from django.db.models import Prefetch
from django.utils import timezone

from app.application.compliance.project_report import ProjectReport
from app.application.standard_results import current_results
from app.domain.compliance import ComplianceReport, ControlResult, ReportSelection
from app.domain.evidence import EvidenceSummary
from app.domain.importance import Importance
from app.domain.models import Evidence, Project, ProjectStandard, StandardExecution
from app.domain.standard_criteria import language_matches


class ProjectReportBuilder:
    """Builds how a project holds its attached standards right now: each
    attached standard's current result on its home branch (the one project
    health reads, ``standard_results``), with its verified evidence."""

    def build(
        self,
        project: Project,
        generated_by: str = "",
        selection: ReportSelection = ReportSelection.ALL,
        with_evidence: bool = True,
    ) -> ProjectReport:
        attachments = (
            ProjectStandard.objects.filter(project=project, standard__archived_at__isnull=True)
            .select_related("project", "standard")
            .order_by("standard__name")
        )
        latest = {str(r.standard_id): r.pk for r in current_results([project])}
        executions = {
            str(e.standard_id): e
            for e in StandardExecution.objects.filter(pk__in=latest.values())
            .select_related("project", "standard_version", "commit_check")
            .prefetch_related(Prefetch("evidence", queryset=Evidence.objects.order_by("ordinal")))
        }
        controls = []
        appendix = {}
        for attachment in attachments:
            key = str(attachment.standard_id)
            run = executions.get(key)
            controls.append(self._control(attachment, run))
            if run is not None:
                appendix[key] = [self._item(e) for e in run.evidence.all()]
        report = ComplianceReport(
            project=self._project(project),
            generated_at=timezone.now().replace(microsecond=0),
            generated_by=generated_by,
            controls=tuple(controls),
            evidence=appendix,
            selection=selection,
            with_evidence=with_evidence,
        )
        return ProjectReport(report=report, executions=executions)

    @staticmethod
    def _control(attachment: ProjectStandard, run: StandardExecution | None) -> ControlResult:
        standard = attachment.standard
        if run is None:
            return ControlResult(
                standard_id=str(standard.pk), standard_name=standard.name,
                importance=Importance(attachment.importance), status=None, score=None, message="",
                ran_at=None, revision="", standard_version=None, evidence=EvidenceSummary(),
                applies=language_matches(
                    (standard.criteria or {}).get("languages", []), attachment.project.languages or []
                ),
            )
        check = run.commit_check
        return ControlResult(
            standard_id=str(standard.pk),
            standard_name=standard.name,
            # The importance the run was weighed by, as the score was.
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

    @staticmethod
    def _item(evidence: Evidence) -> dict:
        return {
            "kind": evidence.kind,
            "supports": evidence.supports,
            "claim": evidence.claim,
            "scope": evidence.scope,
            "path": evidence.path,
            "start_line": evidence.start_line,
            "end_line": evidence.end_line,
            "start_column": evidence.start_column,
            "end_column": evidence.end_column,
            "quote": evidence.quote,
            "revision": evidence.revision,
            "verification": {
                "state": evidence.state,
                "note": evidence.note,
                "observed": evidence.observed,
                "observed_start_line": evidence.observed_start_line,
                "observed_end_line": evidence.observed_end_line,
                "observed_start_column": evidence.observed_start_column,
                "observed_end_column": evidence.observed_end_column,
                "content_sha256": evidence.content_sha256,
                "verified_at": evidence.verified_at.isoformat() if evidence.verified_at else None,
            },
        }

    @staticmethod
    def _project(project: Project) -> dict:
        return {
            "id": str(project.pk),
            "name": project.name,
            "workspace": project.tenant.name,
            "platform": project.platform,
            "repository": project.repository_label,
            "default_branch": project.default_branch,
            "web_url": project.web_url,
            "lifecycle": project.lifecycle,
        }
