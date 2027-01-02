"""Workspace settings, Dependency map: change the setting and "Guess now",
both answered in place with the section (``DependencyMapSection``)."""
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.http import require_POST

from app.application.dependency_map import DependencyMapGuessing, DependencyMapSettings
from app.domain.dependency_map import InvalidMapSetting, MapGuessingOff, MapSchedulePreset
from app.domain.schedules import InvalidSchedule
from app.domain.workspace_permissions import Permission
from app.presentation.dependency_map_section import DependencyMapSection
from app.presentation.htmx import toast
from app.presentation.permission_guard import needs
from app.workspace_access import can

TEMPLATE = "partials/dependency_map_setting.html"


def _section(request, error: str = ""):
    section = DependencyMapSection.of(request.tenant, can(request, Permission.MANAGE_SETTINGS), error)
    return render(request, TEMPLATE, {"map_section": section})


@login_required
@require_POST
@needs(Permission.MANAGE_SETTINGS)
def set_dependency_map(request):
    """Save the Dependency map setting: on/off, a preset or custom cron in a
    time zone, and the model. Admins only."""
    post = request.POST
    preset = MapSchedulePreset.named(post.get("preset", ""))
    schedule = preset.cron if preset else post.get("schedule", "")
    try:
        DependencyMapSettings.change(
            request.tenant,
            by=request.user,
            enabled=post.get("enabled") == "on",
            schedule=schedule,
            time_zone=post.get("time_zone", "") or "UTC",
            model=post.get("model") or None,
        )
    except (InvalidMapSetting, InvalidSchedule) as exc:
        return toast(_section(request, str(exc)), str(exc), "error")
    return toast(_section(request), "Dependency map setting saved.")


@login_required
@require_POST
@needs(Permission.MANAGE_SETTINGS)
def guess_dependency_map_now(request):
    """Guess every project again now, changed or not. Admins only, and only
    while guessing is on."""
    try:
        queued = DependencyMapGuessing.guess_now(request.tenant)
    except MapGuessingOff as exc:
        return toast(_section(request, str(exc)), str(exc), "error")
    message = (
        f"Guessing {queued} project{'' if queued == 1 else 's'} again. Each updates as it finishes."
        if queued else "No projects with a repository to guess."
    )
    return toast(_section(request), message)
