from __future__ import annotations

from collections import Counter
from functools import cached_property

from app.domain.models import Project, Standard
from app.presentation.compliance.pick_group import PickGroup
from app.presentation.compliance.pick_option import PickOption


class ReportPicks:
    """What the report form offers, with what is picked marked: labels and
    standards, stacks and projects. Labels and stacks with nothing in them
    are offered only while picked."""

    def __init__(self, form):
        self._form = form
        self._tenant = form.tenant

    @property
    def all_projects(self) -> bool:
        return self._form["projects_from"].value() != "picked"

    @cached_property
    def standards(self) -> list[PickOption]:
        rows = Standard.objects.filter(tenant=self._tenant).order_by("name").prefetch_related("labels")
        return self._options(rows, "standards", lambda s: s.labels.all(), lambda s: s.description)

    @cached_property
    def projects(self) -> list[PickOption]:
        rows = Project.objects.filter(tenant=self._tenant).order_by("name").prefetch_related("stacks")
        return self._options(
            rows, "projects", lambda p: p.stacks.all(), lambda p: "/".join(filter(None, (p.full_path, p.root_path)))
        )

    @property
    def labels(self) -> list[PickGroup]:
        return self._groups("labels", self.standards)

    @property
    def stacks(self) -> list[PickGroup]:
        return self._groups("stacks", self.projects)

    def _options(self, rows, field, groups, note) -> list[PickOption]:
        chosen = self._form.chosen(field)
        return [
            PickOption(
                id=str(row.pk), name=row.name, note=note(row),
                groups=tuple((str(g.pk), g.name) for g in groups(row)), picked=str(row.pk) in chosen,
            )
            for row in rows
        ]

    def _groups(self, field, options) -> list[PickGroup]:
        chosen = self._form.chosen(field)
        sizes = Counter(id for option in options for id, _ in option.groups)
        rows = self._form.fields[field].queryset.order_by("name")
        return [
            PickGroup(str(g.pk), g.name, sizes[str(g.pk)], str(g.pk) in chosen)
            for g in rows
            if sizes[str(g.pk)] or str(g.pk) in chosen
        ]
