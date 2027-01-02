from __future__ import annotations

import logging
from functools import cached_property

from app.domain.evidence import PathScope
from app.domain.models import CommitCheck, Project
from app.domain.projects.languages import languages_in
from app.domain.standards import FilterSubject
from app.domain.technologies import DetectedTechnologies, TechnologyDetector
from app.infrastructure.platform_client import get_platform_client

logger = logging.getLogger(__name__)


class ContentsScan:
    """Reads the languages and technologies a project has at a commit, and
    keeps what the default branch shows as the project's own. What can't be
    read stays as it was last known."""

    def __init__(self, project: Project, files_at):
        """``files_at(revision)`` gives the project's and its repository's
        files there (``EvidenceSources.for_run``)."""
        self._project = project
        self._files_at = files_at

    def at(self, revision: str, branch: str, committed_at=None, technologies: bool = True) -> FilterSubject:
        """What standards' filters are asked about. Looking for
        ``technologies`` lists the files, so it is left out when no standard
        asks for one."""
        keep = self._speaks_for_the_project(branch, committed_at)
        languages = self._languages_at(revision, keep)
        detected = self._technologies_at(revision, keep) if technologies else None
        return FilterSubject(
            languages=self._project.languages or () if languages is None else languages,
            technologies=self._project.technologies_in_use if detected is None else detected.names,
        )

    def _languages_at(self, revision: str, keep: bool) -> list[str] | None:
        """None when they can't be read: unknown, not "none"."""
        if self._project.is_artifact:
            return None
        if not self._project.root_path:
            if self._on_platform:
                self._remember(languages=self._on_platform)
            return self._on_platform or None
        try:
            files = self._files_at(revision)
            if not files:
                return None
            languages = languages_in(files[PathScope.PROJECT].files())
        except Exception:
            logger.warning("Could not read the languages of %s at %s", self._project.name, revision, exc_info=True)
            return None
        if keep:
            self._remember(languages=languages)
        return languages

    @cached_property
    def _on_platform(self) -> list[str]:
        """Asked once per scan, however many commits it looks at."""
        try:
            client = get_platform_client(self._project.platform_connection)
            return list(client.get_languages(self._project.external_id, full_path=self._project.full_path))
        except Exception:
            logger.warning("Could not read the languages of %s", self._project.name, exc_info=True)
            return []

    def _technologies_at(self, revision: str, keep: bool) -> DetectedTechnologies | None:
        try:
            files = self._files_at(revision)
            if not files:
                return None
            before = DetectedTechnologies.from_dict(self._project.detected_technologies)
            detected = TechnologyDetector(files[PathScope.PROJECT], files[PathScope.REPOSITORY], before).detect()
        except Exception:
            logger.warning("Could not look for technologies in %s at %s", self._project.name, revision, exc_info=True)
            return None
        if keep:
            self._remember(detected_technologies=detected.to_dict())
        return detected

    def _speaks_for_the_project(self, branch: str, committed_at) -> bool:
        """Only the default branch's newest commit does: another branch, or
        an old commit checked again, says nothing about the project."""
        if branch != self._project.default_branch:
            return False
        return not committed_at or not CommitCheck.objects.filter(
            project=self._project, branch=branch, committed_at__gt=committed_at
        ).exists()

    def _remember(self, **contents) -> None:
        changed = {name: value for name, value in contents.items() if getattr(self._project, name) != value}
        for name, value in changed.items():
            setattr(self._project, name, value)
        if changed:
            Project.objects.filter(pk=self._project.pk).update(**changed)
