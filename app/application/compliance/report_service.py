"""Keeping reports: creating and changing them, and saving copies."""
from __future__ import annotations

from django.db import transaction

from app.domain.compliance import ReportFingerprint, WorkspaceReport
from app.domain.models import Report, ReportCopy, Tenant, User


class ReportService:
    @staticmethod
    @transaction.atomic
    def save(tenant: Tenant, picks: dict, *, by: User | None = None, report: Report | None = None) -> Report:
        """Create a report, or change ``report``, from ``picks``: its name,
        description, ``all_projects``, and the labels, standards, stacks and
        projects picked (objects of this workspace)."""
        report = report or Report(tenant=tenant, created_by=by)
        report.name = picks["name"]
        report.description = picks["description"]
        report.all_projects = picks["all_projects"]
        report.save()
        report.labels.set(picks["labels"])
        report.standards.set(picks["standards"])
        # "Every project" already covers them.
        report.stacks.set([] if report.all_projects else picks["stacks"])
        report.projects.set([] if report.all_projects else picks["projects"])
        return report

    @staticmethod
    @transaction.atomic
    def save_copy(report: Report, generated: WorkspaceReport) -> ReportCopy:
        """Keep ``generated`` exactly as it is (rule 9)."""
        content = generated.content()
        copy = ReportCopy.objects.create(
            report=report,
            as_of=generated.moment.at,
            as_of_day=generated.moment.day,
            content=content,
            fingerprint=ReportFingerprint.of(content),
            created_by_name=generated.generated_by,
        )
        items = (item for result in content["results"] for item in result.get("evidence_items", []))
        checked = (item["verification"]["files_checked"] for item in items)
        copy.file_listings.set({files["id"] for files in checked if files})
        return copy
