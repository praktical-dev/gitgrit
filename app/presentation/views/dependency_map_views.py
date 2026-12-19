"""Workspace settings, Dependency map: change the setting and "Guess now",
both answered in place with the section (``DependencyMapSection``)."""
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST

from app.application.dependency_map import DependencyMapGuessing, DependencyMapSettings
from app.domain.dependency_map import InvalidMapSetting, MapGuessingOff, MapSchedulePreset
from app.domain.schedules import InvalidSchedule
from app.presentation.dependency_map_section import DependencyMapSection
from app.presentation.htmx import toast
from app.workspace_access import is_workspace_admin

TEMPLATE = "partials/dependency_map_setting.html"


def _section(request, error: str = ""):
    section = DependencyMapSection.of(request.tenant, is_workspace_admin(request), error)
    return render(request, TEMPLATE, {"map_section": section})


def _deny(request):
    if not request.tenant:
        return HttpResponse("No active workspace.", status=400)
    if not is_workspace_admin(request):
        return toast(_section(request), "Only workspace admins can change this.", "error")
    return None


@login_required
@require_POST
def set_dependency_map(request):
    """Save the Dependency map setting: on/off, a preset or custom cron in a
    time zone, and the model. Admins only."""
    deny = _deny(request)
    if deny:
        return deny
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
def guess_dependency_map_now(request):
    """Guess every project again now, changed or not. Admins only, and only
    while guessing is on."""
    deny = _deny(request)
    if deny:
        return deny
    try:
        queued = DependencyMapGuessing.guess_now(request.tenant)
    except MapGuessingOff as exc:
        return toast(_section(request, str(exc)), str(exc), "error")
    message = (
        f"Guessing {queued} project{'' if queued == 1 else 's'} again. Each updates as it finishes."
        if queued else "No projects with a repository to guess."
    )
    return toast(_section(request), message)
