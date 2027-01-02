from __future__ import annotations

from app.application.cli_sign_in import has_signed_in_cli
from app.domain.models import Membership, PlatformConnection, Project, ProjectStandard, Report, Standard
from app.domain.tours import WorkspaceFact as Fact


class WorkspaceFacts:
    """What is true of a member's workspace right now (``WorkspaceFact``)."""

    @staticmethod
    def of(membership: Membership) -> frozenset[Fact]:
        tenant_id = membership.tenant_id
        standards = Standard.objects.filter(tenant_id=tenant_id)
        # Written here, not installed from the Marketplace.
        own = standards.filter(source_marketplace_standard__isnull=True, source_version__isnull=True)
        found = {
            Fact.HAS_STANDARDS: standards,
            Fact.HAS_CONNECTION: PlatformConnection.objects.filter(tenant_id=tenant_id),
            Fact.HAS_PROJECT: Project.objects.filter(tenant_id=tenant_id),
            Fact.HAS_OWN_STANDARD: own,
            Fact.OWN_STANDARD_ATTACHED: ProjectStandard.objects.filter(standard__in=own),
            Fact.HAS_REPORT: Report.objects.filter(tenant_id=tenant_id),
        }
        facts = {fact for fact, rows in found.items() if rows.exists()}
        if has_signed_in_cli(membership.user):
            facts.add(Fact.AGENT_CONNECTED)
        return frozenset(facts)
