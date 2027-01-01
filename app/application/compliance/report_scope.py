from __future__ import annotations

from dataclasses import dataclass

from django.db.models import Q

from app.domain.models import Project, Report, Stack, Standard, StandardLabel, Tenant


@dataclass(frozen=True)
class ReportScope:
    """What a report covers right now (rule 6): its labels, stacks and
    "every project" resolved to the standards and projects behind them."""

    tenant: Tenant
    labels: tuple[StandardLabel, ...]
    standards: tuple[Standard, ...]
    all_projects: bool
    stacks: tuple[Stack, ...]
    projects: tuple[Project, ...]

    @classmethod
    def of(cls, report: Report) -> ReportScope:
        return cls.resolve(
            report.tenant,
            labels=report.labels.all(),
            standards=report.standards.all(),
            all_projects=report.all_projects,
            stacks=report.stacks.all(),
            projects=report.projects.all(),
        )

    @classmethod
    def resolve(cls, tenant, *, labels, standards, all_projects, stacks, projects) -> ReportScope:
        """The scope of these picks; whatever belongs to another workspace
        is left out."""
        labels = tuple(label for label in labels if label.tenant_id == tenant.pk)
        stacks = () if all_projects else tuple(s for s in stacks if s.tenant_id == tenant.pk)
        covered = Project.objects.filter(tenant=tenant)
        if not all_projects:
            covered = covered.filter(Q(pk__in=[p.pk for p in projects]) | Q(stacks__in=stacks)).distinct()
        return cls(
            tenant=tenant,
            labels=labels,
            standards=tuple(
                Standard.objects.filter(tenant=tenant)
                .filter(Q(pk__in=[s.pk for s in standards]) | Q(labels__in=labels))
                .distinct()
                .order_by("name")
                .prefetch_related("labels")
            ),
            all_projects=all_projects,
            stacks=stacks,
            projects=tuple(covered.select_related("tenant").order_by("name")),
        )
