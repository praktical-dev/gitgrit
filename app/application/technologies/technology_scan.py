from __future__ import annotations

import logging

from app.domain.evidence import PathScope
from app.domain.models import CommitCheck, Project
from app.domain.technologies import DetectedTechnologies, TechnologyDetector

logger = logging.getLogger(__name__)


class TechnologyScan:
    """Looks at a project's files at a commit for the technologies in use."""

    def __init__(self, project: Project, files_at):
        """``files_at(revision)`` gives the project's and its repository's
        files there (``EvidenceSources.for_run``)."""
        self._project = project
        self._files_at = files_at

    def at(self, revision: str) -> DetectedTechnologies | None:
        """None when the files can't be listed: unknown, not "none"."""
        try:
            files = self._files_at(revision)
            if not files:
                return None
            before = DetectedTechnologies.from_dict(self._project.detected_technologies)
            return TechnologyDetector(files[PathScope.PROJECT], files[PathScope.REPOSITORY], before).detect()
        except Exception:
            logger.warning("Could not look for technologies in %s at %s", self._project.name, revision, exc_info=True)
            return None

    def remember(self, detected: DetectedTechnologies, branch: str, committed_at=None) -> None:
        """Keep what the default branch's newest commit shows as what the
        project uses. Another branch, or an old commit checked again, says
        nothing about the project."""
        if branch != self._project.default_branch:
            return
        if committed_at and CommitCheck.objects.filter(
            project=self._project, branch=branch, committed_at__gt=committed_at
        ).exists():
            return
        data = detected.to_dict()
        if data != self._project.detected_technologies:
            self._project.detected_technologies = data
            Project.objects.filter(pk=self._project.pk).update(detected_technologies=data)
