"""The reports a workspace keeps (``app.domain.compliance``, rules 6 to 9):
their list, the form that picks standards and projects, the report as of now
or a past day, and its saved copies."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from app.application.compliance import ReportCoverage, ReportService, WorkspaceReportBuilder
from app.domain.compliance import ReportMoment, ReportSelection
from app.domain.models import Report, ReportCopy
from app.domain.workspace_permissions import Permission
from app.presentation.compliance import ReportPicks, WorkspaceReportPage
from app.presentation.permission_guard import needs
from app.presentation.report_form import ReportForm


def _report(request, pk) -> Report:
    return get_object_or_404(Report.objects.select_related("tenant"), pk=pk, tenant=request.tenant)


def _copy(request, pk, copy_pk) -> ReportCopy:
    return get_object_or_404(
        ReportCopy.objects.select_related("report"), pk=copy_pk, report__pk=pk, report__tenant=request.tenant
    )


def _generate(request, report, choices):
    """The report ``choices`` (GET or POST) asks for: ``date``, ``show`` and
    ``evidence``."""
    return WorkspaceReportBuilder().build(
        report,
        ReportMoment.parse(
            choices.get("date"), request.user.time_zone, timezone.now(), report.tenant.history_days
        ),
        generated_by=request.user.get_full_name() or request.user.get_username(),
        selection=ReportSelection.parse(choices.get("show")),
        with_evidence=choices.get("evidence") != "0",
    )


@login_required
def report_list(request):
    if not request.tenant:
        return redirect("dashboard")
    now = ReportMoment.now(timezone.now())
    reports = Report.objects.filter(tenant=request.tenant).select_related("tenant").prefetch_related(
        "labels", "standards", "stacks", "projects"
    )
    rows = [
        {
            "report": report,
            "generated": WorkspaceReportBuilder().build(report, now, with_evidence=False),
            "last_copy": report.copies.defer("content").first(),
        }
        for report in reports
    ]
    return render(request, "pages/report_list.html", {"rows": rows})


def _form_page(request, form, report=None):
    return render(request, "pages/report_form.html", {"form": form, "report": report, "picks": ReportPicks(form)})


@login_required
@needs(Permission.MANAGE_REPORTS)
def create_report(request):
    if not request.tenant:
        return redirect("dashboard")
    form = ReportForm(request.tenant, request.POST or None)
    if request.method == "POST" and form.is_valid():
        report = ReportService.save(request.tenant, form.cleaned_data, by=request.user)
        return redirect("report_detail", pk=report.pk)
    return _form_page(request, form)


@login_required
@needs(Permission.MANAGE_REPORTS)
def edit_report(request, pk):
    report = _report(request, pk)
    form = ReportForm(request.tenant, request.POST or None, report=report)
    if request.method == "POST" and form.is_valid():
        ReportService.save(request.tenant, form.cleaned_data, report=report)
        return redirect("report_detail", pk=report.pk)
    return _form_page(request, form, report)


@login_required
@require_POST
@needs(Permission.MANAGE_REPORTS)
def report_coverage(request):
    """What the form's picks cover right now, shown beside them (HTMX)."""
    if not request.tenant:
        return HttpResponse(status=404)
    coverage = ReportCoverage.of(ReportForm(request.tenant, request.POST).scope())
    return render(request, "partials/report_coverage.html", {"coverage": coverage})


@login_required
@require_POST
@needs(Permission.MANAGE_REPORTS)
def delete_report(request, pk):
    report = _report(request, pk)
    name = report.name
    report.delete()
    messages.success(request, f'Report "{name}" deleted.')
    return redirect("report_list")


@login_required
def report_detail(request, pk):
    report = _report(request, pk)
    generated = _generate(request, report, request.GET)
    now, zone = timezone.now(), request.user.time_zone
    return render(
        request,
        "pages/report_detail.html",
        {
            "report": report,
            "page": WorkspaceReportPage(generated.content()),
            "copies": report.copies.defer("content"),
            "selections": list(ReportSelection),
            "choices": {
                "date": generated.moment.day.isoformat() if generated.moment.day else "",
                "show": generated.selection.value,
                "evidence": "1" if generated.with_evidence else "0",
            },
            "today": ReportMoment.today(zone, now),
            "earliest": ReportMoment.earliest_day(zone, now, report.tenant.history_days),
        },
    )


@login_required
@require_POST
@needs(Permission.MANAGE_REPORTS)
def save_report_copy(request, pk):
    report = _report(request, pk)
    copy = ReportService.save_copy(report, _generate(request, report, request.POST))
    return redirect("report_copy", pk=report.pk, copy_pk=copy.pk)


@login_required
def report_copy(request, pk, copy_pk):
    copy = _copy(request, pk, copy_pk)
    return render(
        request,
        "pages/report_copy.html",
        {"copy": copy, "report": copy.report, "page": WorkspaceReportPage(copy.content)},
    )


@login_required
@require_POST
@needs(Permission.MANAGE_REPORTS)
def delete_report_copy(request, pk, copy_pk):
    _copy(request, pk, copy_pk).delete()
    messages.success(request, "Copy deleted.")
    return redirect("report_detail", pk=pk)
