"""Evidence opened from its card: quoted lines marked in their file, a file
on its own page, and the files an "absent" check looked through."""
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, render

from app.application.evidence import EvidenceFile
from app.domain.evidence import EvidenceKind
from app.domain.models import Evidence, FileListing
from app.presentation.evidence import EvidenceView, HighlightedLines


def _evidence(request, pk, **filters) -> Evidence:
    return get_object_or_404(
        Evidence.objects.select_related("execution__project", "execution__standard"),
        pk=pk,
        execution__project__tenant=request.tenant,
        **filters,
    )


@login_required
def evidence_proof(request, pk):
    """Quoted lines in their file: in a dialog (HTMX), or as a page of its
    own to link to."""
    evidence = _evidence(request, pk, kind=EvidenceKind.QUOTE)
    context = {"ev": EvidenceView.of(evidence, evidence.execution.project), "execution": evidence.execution}
    template = "partials/evidence_proof.html" if request.htmx else "pages/evidence_proof.html"
    return render(request, template, context)


@login_required
def evidence_file(request, pk):
    """A file the evidence names, whole, read now at the run's revision, the
    cited lines marked: inside the dialog (HTMX), or as a page."""
    evidence = _evidence(request, pk)
    view = EvidenceView.of(evidence, evidence.execution.project)
    path = request.GET.get("path") or evidence.path
    if path not in (*view.matches, *([evidence.path] if view.is_quote else [])):
        raise Http404
    content = EvidenceFile().read(evidence, path)
    lines = HighlightedLines.of(content.text, content.first_line, view.marked_span) if content.text else []
    context = {"ev": view, "file": content, "lines": lines, "path": path, "execution": evidence.execution}
    template = "partials/evidence_file.html" if request.htmx else "pages/evidence_file.html"
    return render(request, template, context)


@login_required
def evidence_files(request, pk):
    """The files an absent check looked through (HTMX, inside the card)."""
    listing = get_object_or_404(FileListing, pk=pk, tenant=request.tenant)
    return render(request, "partials/evidence_files.html", {"listing": listing})
