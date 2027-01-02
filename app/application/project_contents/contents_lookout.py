from __future__ import annotations

from django.utils.dateparse import parse_datetime

from app.application.project_contents.contents_scan import ContentsScan
from app.domain.models import Project


class ContentsLookout:
    """A change that no standard runs on, only because none was for the
    project's languages and technologies: look at it in the background, and
    check it after all when it brings one of them in."""

    def __init__(self, project: Project):
        self._project = project

    def ask(self, change: dict) -> None:
        """``change``: what ``standard_runs.queue_change`` takes."""
        from app.tasks import look_at_project_contents

        look_at_project_contents.configure(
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
            scan = ContentsScan(self._project, lambda revision: engine.files_at(self._project, revision))
            subject = scan.at(change["commit_sha"] or branch, branch, parse_datetime(change["committed_at"] or ""))
        finally:
            engine.close()
        # This change is decided by what it holds itself, whatever its branch.
        return queue_change(self._project, **change, contents=subject)
