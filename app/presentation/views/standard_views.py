import json
from functools import cached_property

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from app.presentation.evidence import EvidenceView
from app.presentation.bulk_edit_answer import BulkEditAnswer
from app.application.standard_results import current_results
from app.application.standard_bulk_edit import StandardBulkEdit
from app.application.standard_service import StandardService, create_standard_version
from app.domain.models import (
    DraftCannotBeEnabled,
    Standard,
    StandardExecution,
    StandardLabel,
    StandardVersion,
)
from app.domain.standards import StandardCode, StandardFilters, StandardReferences, InvalidReference
from app.domain.technologies import Technology
from app.domain.workspace_permissions import Permission
from app.infrastructure.sandbox.runner import SandboxRunner
from app.presentation.permission_guard import NeedsPermission, needs
from app.presentation.smart_table import StandardRow
from app.presentation.standard_example import StandardExample

EVENT_CHOICES = ["push", "pull_request", "tag"]
LANGUAGE_CHOICES = [
    "python", "javascript", "typescript", "go", "java", "ruby",
    "rust", "c", "c++", "c#", "php", "swift", "kotlin", "scala",
]


def kept_filters(request) -> dict:
    """The filters as chosen, for a form that comes back with an error."""
    if request.method != "POST":
        return {}
    filters = posted_filters(request.POST)
    return {
        "selected_events": filters.event.events,
        "ref_pattern": filters.branch.pattern,
        "selected_languages": filters.language.languages,
        "selected_technologies": filters.technology.technologies,
    }


def posted_filters(posted) -> StandardFilters:
    """The filters chosen on the standard's form."""
    return StandardFilters.of(
        posted.getlist("events"), posted.get("ref_pattern", ""), posted.getlist("languages"),
        Technology.known(posted.getlist("technologies")),
    )


class StandardListView(LoginRequiredMixin, ListView):
    template_name = "pages/standard_list.html"
    context_object_name = "standards"

    def get_queryset(self):
        tenant = self.request.tenant
        if not tenant:
            return Standard.objects.none()
        return (
            Standard.objects.filter(tenant=tenant)
            .prefetch_related("labels")
            .select_related("source_marketplace_standard")
        )

    def get_context_data(self, **kwargs):
        """A row per standard (``StandardRow``): how many projects it is on
        and how many of them it passes or fails; the page's smart table sorts
        and groups them in place."""
        context = super().get_context_data(**kwargs)
        context["rows"] = StandardRow.for_standards(context["standards"])
        # The bulk bar's label menu.
        context["labels"] = StandardLabel.objects.filter(tenant=self.request.tenant).order_by("name")
        return context


class CreateStandardView(LoginRequiredMixin, NeedsPermission, CreateView):
    permission = Permission.MANAGE_STANDARDS
    template_name = "pages/standard_form.html"
    model = Standard
    fields = ["name", "description", "remediation", "code", "enabled", "draft"]

    def dispatch(self, request, *args, **kwargs):
        if not request.tenant:
            messages.error(request, "No active workspace.")
            return redirect("dashboard")
        return super().dispatch(request, *args, **kwargs)

    @cached_property
    def example(self) -> StandardExample | None:
        """The example the page opens with (``?example=``), if any."""
        return StandardExample.named(self.request.GET.get("example", ""))

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        if self.example and self.request.method == "GET":
            kwargs["instance"] = self.example.as_standard()
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["event_choices"] = EVENT_CHOICES
        context["language_choices"] = LANGUAGE_CHOICES
        context["technology_choices"] = [t.value for t in Technology]
        context["tenant_labels"] = StandardLabel.objects.filter(tenant=self.request.tenant)
        context["example"] = self.example
        context["selected_events"] = self.example.events if self.example else []
        context["selected_languages"] = []
        context["selected_technologies"] = []
        context["selected_label_ids"] = []
        context["ref_pattern"] = ""
        context.update(kept_filters(self.request))
        context["references"] = self.request.POST.get("references", "")
        context["is_edit"] = False
        return context

    def form_valid(self, form):
        try:
            StandardCode(form.cleaned_data.get("code", "")).check()
        except ValueError as e:
            form.add_error("code", str(e))
            return self.form_invalid(form)
        try:
            form.instance.references = StandardReferences.parse(self.request.POST.get("references", "")).to_list()
        except InvalidReference as e:
            form.add_error(None, str(e))
            return self.form_invalid(form)
        form.instance.tenant = self.request.tenant
        form.instance.criteria = posted_filters(self.request.POST).to_criteria()
        # Drafts never run, so a draft can only be disabled.
        if form.instance.draft:
            form.instance.enabled = False
        test_cases_raw = self.request.POST.get("test_cases", "[]")
        try:
            form.instance.test_cases = json.loads(test_cases_raw)
        except json.JSONDecodeError:
            form.instance.test_cases = []
        self.object = form.save()
        self._save_labels()
        runs = create_standard_version(self.object, self.request.user, "Created")
        messages.success(self.request, f'Standard "{self.object.name}" created.')
        if runs:
            messages.info(self.request, runs["message"])
        return redirect("standard_detail", pk=self.object.pk)

    def _save_labels(self):
        label_ids = self.request.POST.getlist("labels")
        new_label = self.request.POST.get("new_label", "").strip()
        labels = list(StandardLabel.objects.filter(pk__in=label_ids, tenant=self.request.tenant))
        if new_label:
            for name in [n.strip() for n in new_label.split(",") if n.strip()]:
                label, _ = StandardLabel.objects.get_or_create(
                    tenant=self.request.tenant, name=name,
                )
                labels.append(label)
        self.object.labels.set(labels)


class StandardExecutionDetailView(LoginRequiredMixin, DetailView):
    """Full detail of a single standard execution — message, violations, token
    usage, and the chronological execution log — for debugging failures."""

    template_name = "pages/standard_execution_detail.html"
    context_object_name = "execution"

    def get_queryset(self):
        tenant = self.request.tenant
        if not tenant:
            return StandardExecution.objects.none()
        return StandardExecution.objects.filter(
            project__tenant=tenant
        ).select_related("project", "standard").prefetch_related("evidence")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["evidence_items"] = EvidenceView.all_of(self.object)
        ctx["evidence_summary"] = self.object.evidence_summary
        # Whether the project's compliance report reads this very run.
        ctx["in_report"] = any(r.pk == self.object.pk for r in current_results([self.object.project]))
        return ctx


class StandardDetailView(LoginRequiredMixin, DetailView):
    template_name = "pages/standard_detail.html"
    context_object_name = "standard"

    def get_queryset(self):
        tenant = self.request.tenant
        if not tenant:
            return Standard.objects.none()
        return Standard.objects.filter(tenant=tenant).select_related(
            "source_marketplace_standard"
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["versions"] = (
            self.object.versions.select_related("changed_by")
            .order_by("-version")[:20]
        )
        return ctx


class EditStandardView(LoginRequiredMixin, NeedsPermission, UpdateView):
    permission = Permission.MANAGE_STANDARDS
    template_name = "pages/standard_form.html"
    model = Standard
    fields = ["name", "description", "remediation", "code", "enabled", "draft"]

    def get_queryset(self):
        tenant = self.request.tenant
        if not tenant:
            return Standard.objects.none()
        return Standard.objects.filter(tenant=tenant)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["event_choices"] = EVENT_CHOICES
        context["language_choices"] = LANGUAGE_CHOICES
        context["technology_choices"] = [t.value for t in Technology]
        context["tenant_labels"] = StandardLabel.objects.filter(tenant=self.request.tenant)
        criteria = self.object.criteria or {}
        context["selected_events"] = criteria.get("events", [])
        context["selected_languages"] = criteria.get("languages", [])
        context["selected_technologies"] = criteria.get("technologies", [])
        context["selected_label_ids"] = list(
            self.object.labels.values_list("pk", flat=True)
        )
        context["ref_pattern"] = criteria.get("ref", "")
        context.update(kept_filters(self.request))
        context["references"] = self.request.POST.get("references", "\n".join(self.object.references))
        context["is_edit"] = True
        return context

    def form_valid(self, form):
        try:
            StandardCode(form.cleaned_data.get("code", "")).check()
        except ValueError as e:
            form.add_error("code", str(e))
            return self.form_invalid(form)
        try:
            form.instance.references = StandardReferences.parse(self.request.POST.get("references", "")).to_list()
        except InvalidReference as e:
            form.add_error(None, str(e))
            return self.form_invalid(form)
        form.instance.criteria = posted_filters(self.request.POST).to_criteria()
        # Drafts never run, so a draft can only be disabled.
        if form.instance.draft:
            form.instance.enabled = False
        test_cases_raw = self.request.POST.get("test_cases", "[]")
        try:
            form.instance.test_cases = json.loads(test_cases_raw)
        except json.JSONDecodeError:
            form.instance.test_cases = []
        self.object = form.save()
        self._save_labels()
        runs = create_standard_version(self.object, self.request.user, "Updated")
        messages.success(self.request, f'Standard "{self.object.name}" updated.')
        if runs:
            messages.info(self.request, runs["message"])
        return redirect("standard_detail", pk=self.object.pk)

    def _save_labels(self):
        label_ids = self.request.POST.getlist("labels")
        new_label = self.request.POST.get("new_label", "").strip()
        labels = list(StandardLabel.objects.filter(pk__in=label_ids, tenant=self.request.tenant))
        if new_label:
            for name in [n.strip() for n in new_label.split(",") if n.strip()]:
                label, _ = StandardLabel.objects.get_or_create(
                    tenant=self.request.tenant, name=name,
                )
                labels.append(label)
        self.object.labels.set(labels)


class StandardVersionDetailView(LoginRequiredMixin, DetailView):
    template_name = "pages/standard_version_detail.html"
    context_object_name = "version"

    def get_queryset(self):
        tenant = self.request.tenant
        if not tenant:
            return StandardVersion.objects.none()
        return StandardVersion.objects.filter(
            standard__tenant=tenant
        ).select_related("standard", "changed_by")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["standard"] = self.object.standard
        ctx["is_current"] = not StandardVersion.objects.filter(
            standard=self.object.standard, version__gt=self.object.version
        ).exists()
        return ctx


@login_required
@require_POST
@needs(Permission.MANAGE_STANDARDS)
def revert_standard_version(request, pk):
    tenant = request.tenant
    if not tenant:
        messages.error(request, "No active workspace.")
        return redirect("standard_list")

    version = get_object_or_404(
        StandardVersion, pk=pk, standard__tenant=tenant
    )
    standard = version.standard
    standard.code = version.code
    standard.description = version.description
    standard.remediation = version.remediation
    standard.references = version.references
    standard.criteria = version.criteria
    standard.test_cases = version.test_cases
    standard.save()

    # Restore labels
    label_objs = []
    for name in version.labels_snapshot:
        label, _ = StandardLabel.objects.get_or_create(
            tenant=tenant, name=name
        )
        label_objs.append(label)
    standard.labels.set(label_objs)

    runs = create_standard_version(standard, request.user, f"Reverted to v{version.version}")

    messages.success(request, f'Reverted "{standard.name}" to v{version.version}.')
    if runs:
        messages.info(request, runs["message"])
    return redirect("standard_detail", pk=standard.pk)


@login_required
@require_POST
@needs(Permission.MANAGE_STANDARDS)
def delete_standard(request, pk):
    tenant = request.tenant
    if not tenant:
        messages.error(request, "No active workspace.")
        return redirect("standard_list")

    standard = get_object_or_404(Standard, pk=pk, tenant=tenant)
    name = standard.name
    standard.archive()
    messages.success(request, f'Standard "{name}" deleted.')
    return redirect("standard_list")


@login_required
@require_POST
@needs(Permission.MANAGE_STANDARDS)
def toggle_standard(request, pk):
    tenant = request.tenant
    if not tenant:
        messages.error(request, "No active workspace.")
        return redirect("standard_list")

    standard = get_object_or_404(Standard, pk=pk, tenant=tenant)
    try:
        result = StandardService().set_enabled(tenant, request.user, standard.pk, not standard.enabled)
    except DraftCannotBeEnabled:
        # Drafts never run, so a draft can only be disabled.
        msg = (
            "Draft standards can't be enabled — edit the standard and turn "
            "off Draft first."
        )
        if request.headers.get("HX-Request"):
            url = reverse("toggle_standard", kwargs={"pk": standard.pk})
            return HttpResponse(
                f'<span hx-post="{url}" hx-swap="outerHTML"'
                f' class="badge badge-error badge-sm cursor-pointer"'
                f' title="{msg}">Disabled</span>'
            )
        messages.info(request, msg)
        return redirect("standard_list")
    standard.enabled = result["enabled"]
    run_summary = result["runs"]

    if request.headers.get("HX-Request"):
        label = "Enabled" if standard.enabled else "Disabled"
        badge_class = "badge-success" if standard.enabled else "badge-error"
        url = reverse("toggle_standard", kwargs={"pk": standard.pk})
        return HttpResponse(
            f'<span hx-post="{url}" hx-swap="outerHTML"'
            f' class="badge {badge_class} badge-sm cursor-pointer"'
            f' title="Click to toggle">{label}</span>'
        )

    state = "enabled" if standard.enabled else "disabled"
    messages.success(request, f'Standard "{standard.name}" {state}.')
    if run_summary:
        messages.info(request, run_summary["message"])
    return redirect("standard_list")


@login_required
@require_POST
@needs(Permission.MANAGE_STANDARDS, as_json=True)
def run_standard_test(request):
    """Run standard code against a test case input. Returns JSON result."""
    try:
        body = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    code = body.get("code", "")
    mock_data = body.get("input", {})

    if not code.strip():
        return JsonResponse({"error": "No standard code provided"}, status=400)

    input_config = {
        "platform": "mock",
        "project_id": "test",
        "access_token": None,
        "mock_data": mock_data,
    }

    # Make LLM standards testable in the editor: attach the workspace's roles so
    # evaluate(project, llm) runs against the mock repo just like a real run.
    if request.tenant:
        from app.application.standard_engine import resolve_llm_roles

        llm_roles = resolve_llm_roles(request.tenant)
        if llm_roles:
            input_config["llm_roles"] = llm_roles

    # Like a real run: only a standard that asks for the llm gets the roles.
    from app.domain.sandbox_runs import SandboxInput

    runner = SandboxRunner()
    result = runner.run(code, SandboxInput.for_standard(input_config, code).config)
    result.pop("resources", None)
    return JsonResponse(result)


@login_required
@require_POST
@needs(Permission.MANAGE_STANDARDS)
def bulk_edit_standards(request):
    """The Standards page's bulk bar: enable, disable, label, unlabel or
    delete the selected standards (``StandardBulkEdit``)."""
    return BulkEditAnswer.to(request, StandardBulkEdit)
