from __future__ import annotations

from django import forms

from app.application.compliance import ReportScope
from app.domain.models import Project, Report, Stack, Standard, StandardLabel


class ReportForm(forms.Form):
    """A report's name and picks. Everything offered and accepted belongs to
    the workspace."""

    name = forms.CharField(max_length=255, error_messages={"required": "Give the report a name."})
    description = forms.CharField(required=False)
    labels = forms.ModelMultipleChoiceField(StandardLabel.objects.none(), required=False)
    standards = forms.ModelMultipleChoiceField(Standard.objects.none(), required=False)
    projects_from = forms.ChoiceField(choices=[("all", "All"), ("picked", "Picked")], required=False)
    stacks = forms.ModelMultipleChoiceField(Stack.objects.none(), required=False)
    projects = forms.ModelMultipleChoiceField(Project.objects.none(), required=False)

    def __init__(self, tenant, *args, report: Report | None = None, **kwargs):
        self.tenant = tenant
        if report is not None:
            kwargs["initial"] = {
                "name": report.name,
                "description": report.description,
                "labels": [x.pk for x in report.labels.all()],
                "standards": [x.pk for x in report.standards.all()],
                "projects_from": "all" if report.all_projects else "picked",
                "stacks": [x.pk for x in report.stacks.all()],
                "projects": [x.pk for x in report.projects.all()],
            }
        super().__init__(*args, **kwargs)
        for name, model in (
            ("labels", StandardLabel), ("standards", Standard), ("stacks", Stack), ("projects", Project),
        ):
            self.fields[name].queryset = model.objects.filter(tenant=tenant)

    def clean(self):
        picks = super().clean()
        picks["all_projects"] = picks.get("projects_from") != "picked"
        if not picks.get("labels") and not picks.get("standards"):
            self.add_error("standards", "Pick at least one label or standard.")
        if not picks["all_projects"] and not picks.get("stacks") and not picks.get("projects"):
            self.add_error("projects", "Pick at least one stack or project, or every project.")
        return picks

    def scope(self) -> ReportScope:
        """What the picks made so far cover, also while the form is not
        complete yet."""
        self.is_valid()
        picks = self.cleaned_data
        return ReportScope.resolve(
            self.tenant,
            labels=picks.get("labels") or (),
            standards=picks.get("standards") or (),
            all_projects=picks.get("all_projects", True),
            stacks=picks.get("stacks") or (),
            projects=picks.get("projects") or (),
        )

    def chosen(self, name: str) -> set[str]:
        """The ids ticked in ``name``, as the page marks them."""
        value = self[name].value() or []
        return {str(v) for v in value}
