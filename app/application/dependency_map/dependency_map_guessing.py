from __future__ import annotations

from app.application.dependency_map.dependency_map_queue import DependencyMapQueue
from app.application.dependency_map.dependency_map_settings import DependencyMapSettings
from app.domain.dependency_map import MapGuessingOff


class DependencyMapGuessing:
    """ "Guess now": guess these projects again whatever changed (rule 3),
    unless guessing is off (rule 1)."""

    @staticmethod
    def guess_now(tenant, projects=None) -> int:
        """Queue a forced guess of each of ``projects`` (default: every
        project of the workspace that has a repository). Raises
        ``MapGuessingOff``. Returns how many projects were asked for; ones
        already queued are coalesced."""
        from app.domain.models import Platform, Project

        MapGuessingOff.check(DependencyMapSettings.of(tenant).enabled)
        if projects is None:
            projects = Project.objects.filter(tenant=tenant)
        ids = list(projects.exclude(platform=Platform.ARTIFACT).values_list("pk", flat=True))
        for project_id in ids:
            DependencyMapQueue.enqueue(project_id)
        return len(ids)
