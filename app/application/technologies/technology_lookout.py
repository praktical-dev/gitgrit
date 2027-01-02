from __future__ import annotations

from django.utils.dateparse import parse_datetime

from app.application.technologies.technology_scan import TechnologyScan
from app.domain.models import Project


class TechnologyLookout:
    """A change that no standard runs on, only because the project did not use
    their technologies: look at its files in the background, and check it
    after all when it brings one of them in."""

    def __init__(self, project: Project):
        self._project = project

    def ask(self, change: dict) -> None:
        """``change``: what ``standard_runs.queue_change`` takes."""
        from app.tasks import look_for_technologies

        look_for_technologies.configure(
            lock=f"standards:{self._project.pk}",
        ).defer(project_id=str(self._project.pk), change=change)

    def look(self, change: dict) -> dict | None:
        """The summary of what it queued, None when nothing applies."""
        from app.application.standard_engine import StandardEngine
        from app.application.standard_runs import queue_change
        from app.domain.standards import BranchFilter

        branch = BranchFilter.name_of(change["ref"]) or self._project.default_branch
        engine = StandardEngine()
        try:
            scan = TechnologyScan(self._project, lambda revision: engine.files_at(self._project, revision))
            detected = scan.at(change["commit_sha"] or branch)
        finally:
            engine.close()
        if detected is None:
            return None
        scan.remember(detected, branch, parse_datetime(change["committed_at"] or ""))
        # This change is decided by its own files, whatever its branch.
        self._project.detected_technologies = detected.to_dict()
        return queue_change(self._project, **change, look=False)
