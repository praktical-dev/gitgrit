"""The runtime dashboards: a workspace's Run times page (any member), and the
admin dashboard's Run times and Host & sizing sections (superusers). The
period, and on the workspace page the filters, swap the content in place
over HTMX."""
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render

from app.application.runtimes.host_sizing import HostSizing
from app.application.runtimes.queue_now import QueueNow
from app.application.runtimes.system_runtimes import SystemRuntimes
from app.application.runtimes.workspace_runtimes import WorkspaceRuntimes
from app.domain.runtimes import RuntimePeriod
from app.presentation.runtimes.admin_runtimes_section import AdminRuntimesSection
from app.presentation.runtimes.host_sizing_section import HostSizingSection
from app.presentation.runtimes.workspace_runtimes_page import WorkspaceRuntimesPage


@login_required
def workspace_runtimes(request):
    if not request.tenant:
        return redirect("dashboard")
    runtimes = WorkspaceRuntimes.for_workspace(
        request.tenant,
        RuntimePeriod.parse(request.GET.get("period")),
        standard=request.GET.get("standard", ""),
        project=request.GET.get("project", ""),
        ai=request.GET.get("ai", ""),
    )
    template = "partials/runtimes/workspace_body.html" if request.htmx else "pages/workspace_runtimes.html"
    return render(request, template, {"page": WorkspaceRuntimesPage(runtimes), "r": runtimes})


def _superuser(request):
    if not request.user.is_superuser:
        raise PermissionDenied()


@login_required
def admin_runtimes(request):
    _superuser(request)
    section = AdminRuntimesSection(SystemRuntimes.for_period(RuntimePeriod.parse(request.GET.get("period"))), QueueNow.read())
    return render(request, "partials/runtimes/admin_runtimes.html", {"section": section, "r": section.r})


@login_required
def admin_host_sizing(request):
    _superuser(request)
    period = RuntimePeriod.parse(request.GET.get("period"))
    runs = SystemRuntimes.for_period(period).runs
    section = HostSizingSection(HostSizing.for_period(period, runs))
    return render(request, "partials/runtimes/host_sizing.html", {"section": section, "s": section.s})
