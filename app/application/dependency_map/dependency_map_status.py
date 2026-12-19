from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.application.dependency_map.dependency_map_settings import DependencyMapSettings
from app.application.dependency_map.map_model import MapModel
from app.application.dependency_map.project_guess import ProjectGuess


@dataclass(frozen=True)
class DependencyMapStatus:
    """What to show about a map's guesses: the setting (on, schedule, model,
    next time) and each project's last guess, newest first."""

    enabled: bool
    schedule: str
    time_zone: str
    model_key: str
    model_label: str
    next_run_at: datetime | None
    last_run_at: datetime | None
    projects: tuple[ProjectGuess, ...]

    @classmethod
    def of(cls, tenant, projects=None) -> DependencyMapStatus:
        from app.domain.models import Platform, Project

        setting = DependencyMapSettings.of(tenant)
        rows = (Project.objects.filter(tenant=tenant) if projects is None else projects).exclude(
            platform=Platform.ARTIFACT
        )
        guesses = sorted(
            (
                ProjectGuess(
                    project_id=str(p.pk), project=p.name, status=p.deps_status,
                    status_label=p.get_deps_status_display(), guessed_at=p.deps_analyzed_at,
                    commit=p.deps_commit_sha, model=p.deps_model, error=p.deps_error,
                )
                for p in rows.only(
                    "pk", "name", "deps_status", "deps_analyzed_at", "deps_commit_sha", "deps_model", "deps_error"
                )
            ),
            key=lambda g: (g.guessed_at is None, -(g.guessed_at.timestamp() if g.guessed_at else 0), g.project),
        )
        choice = setting.model_choice
        return cls(
            enabled=setting.enabled, schedule=setting.schedule, time_zone=setting.time_zone,
            model_key=choice.key, model_label=MapModel.label(tenant, choice),
            next_run_at=setting.next_run_at, last_run_at=setting.last_run_at, projects=tuple(guesses),
        )

    @property
    def latest(self) -> ProjectGuess | None:
        """The newest guess, if any project was ever guessed."""
        return next((g for g in self.projects if g.guessed_at), None)
