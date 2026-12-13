"""A project's compliance report: how it holds its attached standards, with
the verified evidence behind each (``app.domain.compliance``). A printable
page, and the same content as JSON with its fingerprint."""
import json

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.utils.text import slugify

from app.application.compliance import ProjectReportBuilder
from app.domain.models import Project
from app.presentation.evidence import EvidenceView


def _report(request, pk):
    project = get_object_or_404(Project.objects.select_related("tenant"), pk=pk, tenant=request.tenant)
    who = request.user.get_full_name() or request.user.get_username()
    return project, ProjectReportBuilder().build(project, generated_by=who)


@login_required
def project_report(request, pk):
    project, built = _report(request, pk)
    report = built.report
    rows = [
        {
            "control": row,
            "execution": built.executions.get(row.standard_id),
            "evidence": EvidenceView.all_of(built.executions[row.standard_id])
            if row.standard_id in built.executions
            else [],
        }
        for row in report.rows
    ]
    return render(
        request,
        "pages/project_report.html",
        {
            "project": project,
            "report": report,
            "rows": rows,
            "exceptions": [r for r in rows if r["control"].is_exception],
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
