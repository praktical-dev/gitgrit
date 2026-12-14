"""One evidence item's proof: the lines GitGrit read around it, the span
marked, and on request the whole file read again at the run's revision."""
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render

from app.application.evidence import EvidenceFile
from app.domain.models import Evidence
from app.presentation.evidence import EvidenceView, HighlightedLines, SourceLink


def _evidence(request, pk) -> Evidence:
    return get_object_or_404(
        Evidence.objects.select_related("execution__project", "execution__standard"),
        pk=pk,
        execution__project__tenant=request.tenant,
    )


@login_required
def evidence_proof(request, pk):
    """The proof in a dialog (HTMX), or as a page of its own to link to."""
    evidence = _evidence(request, pk)
    context = {
        "ev": EvidenceView(evidence, SourceLink.of(evidence, evidence.execution.project)),
        "execution": evidence.execution,
        # The location's link: the whole file, already open.
        "open_file": request.GET.get("file") == "1",
    }
    template = "partials/evidence_proof.html" if request.htmx else "pages/evidence_proof.html"
    return render(request, template, context)


@login_required
def evidence_file(request, pk):
    """The whole file, read now at the run's revision, the span marked."""
    evidence = _evidence(request, pk)
    view = EvidenceView(evidence, "")
    content = EvidenceFile().read(evidence)
    lines = HighlightedLines.of(content.text, content.first_line, view.marked_span) if content.text else []
    return render(request, "partials/evidence_file.html", {"ev": view, "file": content, "lines": lines})
