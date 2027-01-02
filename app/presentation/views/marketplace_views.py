from collections import Counter

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import Http404
from django.shortcuts import redirect
from django.views.decorators.http import require_POST
from django.views.generic import DetailView, ListView, TemplateView

from app.presentation.bulk_edit_answer import BulkEditAnswer
from app.application.marketplace_bulk_install import MarketplaceBulkInstall
from app.application.marketplace_library import label_catalogue
from app.application import marketplace_service
from app.application.errors import NotFoundError
from app.domain.models import MarketplaceStandard
from app.presentation.smart_table import MarketplaceRow


class MarketplaceBrowseView(LoginRequiredMixin, TemplateView):
    """The Marketplace's front page: a tile for each label with a picture."""

    template_name = "pages/marketplace_browse.html"

    def get_context_data(self, **kwargs):
        labels = list(MarketplaceStandard.objects.values_list("suggested_labels", flat=True))
        counts = Counter(name for names in labels for name in set(names))
        return super().get_context_data(
            standard_count=len(labels),
            tiles=[(label, counts[label.name]) for label in label_catalogue().pictured if counts[label.name]],
            **kwargs,
        )


class MarketplaceExploreView(LoginRequiredMixin, ListView):
    """Every standard in one table, a row each (``MarketplaceRow``) with
    whether the workspace has it; the page's smart table filters, sorts and
    groups them in place."""

    template_name = "pages/marketplace_explore.html"
    context_object_name = "standards"
    queryset = MarketplaceStandard.objects.all()

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["rows"] = MarketplaceRow.for_standards(ctx["standards"], self.request.tenant)
        return ctx


class MarketplaceLabelView(MarketplaceExploreView):
    """The standards with one label, in the same table under its picture."""

    def get_queryset(self):
        self.label = label_catalogue().get(self.kwargs["name"])
        if self.label is None:
            raise Http404
        return super().get_queryset().filter(suggested_labels__contains=[self.label.name])

    def get_context_data(self, **kwargs):
        return super().get_context_data(label=self.label, **kwargs)


class MarketplaceStandardPreviewView(LoginRequiredMixin, DetailView):
    template_name = "pages/marketplace_standard_preview.html"
    model = MarketplaceStandard
    slug_url_kwarg = "slug"
    context_object_name = "mp_standard"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        installed = marketplace_service.installed_by_slug(
            self.request.tenant, [self.object]
        ).get(self.object.slug)
        ctx["installed_standard"] = installed
        ctx["update_available"] = marketplace_service.update_available(installed, self.object)
        return ctx


@login_required
@require_POST
def install_marketplace_standard(request, slug):
    tenant = request.tenant
    if not tenant:
        messages.error(request, "No active workspace.")
        return redirect("marketplace_browse")
    try:
        standard, created = marketplace_service.install_standard(tenant, request.user, slug)
    except NotFoundError:
        raise Http404
    if created:
        messages.success(request, f'Installed "{standard.name}" — you can customize it now.')
    else:
        messages.info(request, f'"{standard.name}" is already installed.')
    return redirect("standard_detail", pk=standard.pk)


@login_required
@require_POST
def update_marketplace_standard(request, slug):
    tenant = request.tenant
    if not tenant:
        messages.error(request, "No active workspace.")
        return redirect("marketplace_browse")
    try:
        standard, runs = marketplace_service.update_standard(tenant, request.user, slug)
    except NotFoundError:
        raise Http404
    messages.success(request, f'Updated "{standard.name}" to v{standard.source_version}.')
    # The new version is queued to run on every project the standard is
    # attached to — say so, like every other save path does.
    if runs:
        messages.info(request, runs["message"])
    return redirect("standard_detail", pk=standard.pk)


@login_required
@require_POST
def bulk_install_marketplace(request):
    """The Marketplace's bulk bar: install the selected standards, or update
    the installed ones (``MarketplaceBulkInstall``)."""
    return BulkEditAnswer.to(request, MarketplaceBulkInstall)
