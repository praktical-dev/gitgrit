"""A project's compliance report: how it holds its attached standards, with
the verified evidence behind each (``app.domain.compliance``). A printable
page, and the same content as JSON with its fingerprint."""
import json

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.utils.text import slugify

from app.application.compliance import ProjectReportBuilder
from app.application.standard_results import outcome_counts
from app.domain.compliance import ReportSelection
from app.domain.models import Project
from app.presentation.compliance import ReportSection
from app.presentation.views.project_views import results_context


def _report(request, pk):
    """The report the request asks for: ``show`` picks which results it lists
    (``ReportSelection``), ``evidence=0`` leaves the evidence out."""
    project = get_object_or_404(Project.objects.select_related("tenant"), pk=pk, tenant=request.tenant)
    who = request.user.get_full_name() or request.user.get_username()
    return project, ProjectReportBuilder().build(
        project,
        generated_by=who,
        selection=ReportSelection.parse(request.GET.get("show")),
        with_evidence=request.GET.get("evidence") != "0",
    )


@login_required
def project_report(request, pk):
    project, built = _report(request, pk)
    report = built.report
    return render(
        request,
        "pages/project_report.html",
        {
            # The project's score, as its own page shows it.
            **results_context(project),
            "project": project,
            "report": report,
            "counts": outcome_counts(built.executions.values()),
            "sections": ReportSection.all_of(built),
            "selections": list(ReportSelection),
            "fingerprint": report.fingerprint,
        },
    )


@login_required
def project_report_json(request, pk):
    project, built = _report(request, pk)
    report = built.report
    response = HttpResponse(
        json.dumps(report.to_dict(), indent=2, ensure_ascii=False), content_type="application/json"
    )
    stamp = report.generated_at.strftime("%Y%m%d-%H%M")
    response["Content-Disposition"] = f'attachment; filename="{slugify(project.name)}-compliance-{stamp}.json"'
    return response
