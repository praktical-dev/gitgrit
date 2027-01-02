"""Domain-event subscribers.

Dependency guessing is not started by events: pushes, new projects and
stack changes leave the map to the workspace's schedule and "Guess now"
(``app.application.dependency_map``), which re-guess only what changed.

Coverage-change runs: when the set of runnable standards effectively applying
to a project grows or changes — standards attached, a standard saved, a
standard activated — every attached standard is *queued* to run in the background (same
execution model as the Run button): RUNNING executions are created in the
publisher's request and the ``run_standards`` job fills them in. Handlers
return a summary dict so publish sites can flash feedback; the bus swallows
handler exceptions, so a failed enqueue never fails the mutation it reacted to.

Notification policies register here too.
"""
from __future__ import annotations

import logging

import app.application.notifications.notification_policies as notification_policies
from app.application.event_bus import subscribe
from app.application.standard_runs import enqueue_manual_run, queue_summary_message
from app.domain.events import (
    StandardActivated,
    StandardsAttached,
    StandardSaved,
)
from app.application.tours import TourSubscriber
from app.application.usage import UsageSubscriber

logger = logging.getLogger(__name__)


def _queue_on_project(project, triggered_by) -> dict | None:
    """Queue every runnable standard attached to ``project``, like Run All; the
    enqueue summary, or None when nothing is eligible.

    Not only the standard that changed: the new check expects a result of
    every attached standard, and one it did not run counts as "not run",
    which leaves the commit, and so the project, with no score."""
    return enqueue_manual_run(project, project.standards.all(), triggered_by=triggered_by)


def _summarize(per_project: list[dict]) -> dict | None:
    """Fold per-project enqueue counts into the feedback summary publish sites
    flash to the user and the API returns."""
    per_project = [c for c in per_project if c]
    if not per_project:
        return None
    queued = sum(c["queued"] for c in per_project)
    already_running = sum(c["already_running"] for c in per_project)
    projects = len(per_project)
    target = f"{projects} project{'' if projects == 1 else 's'}"
    return {
        "projects": projects,
        "queued": queued,
        "already_running": already_running,
        "message": queue_summary_message(
            queued, already_running, target, projects=projects
        ),
    }


def _on_standards_attached(event: StandardsAttached) -> dict | None:
    from app.domain.models import Project

    project = Project.objects.filter(
        pk=event.project_id, tenant_id=event.tenant_id
    ).first()
    if project is None:
        return None
    counts = _queue_on_project(project, triggered_by="attached")
    return _summarize([counts] if counts else [])


def _on_standard_changed(event: StandardSaved | StandardActivated) -> dict | None:
    """Saved and activated get the identical reaction: queue the standard to
    re-run on every project it's attached to."""
    from app.domain.models import Standard

    standard = (
        Standard.objects.filter(pk=event.standard_id, tenant_id=event.tenant_id)
        .prefetch_related("projects")
        .first()
    )
    if standard is None:
        return None
    triggered_by = "activated" if isinstance(event, StandardActivated) else "saved"
    per_project = [
        counts
        for project in standard.projects.all()
        if (counts := _queue_on_project(project, triggered_by=triggered_by))
    ]
    return _summarize(per_project)


def register() -> None:
    """Register subscribers. Called once from AppConfig.ready()."""
    subscribe(StandardsAttached, _on_standards_attached)
    subscribe(StandardSaved, _on_standard_changed)
    subscribe(StandardActivated, _on_standard_changed)
    notification_policies.register()
    UsageSubscriber.register()
    TourSubscriber.register()
