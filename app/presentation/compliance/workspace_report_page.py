from __future__ import annotations

from datetime import date, datetime
from functools import cached_property

from app.application.compliance import EvidenceContent, ProjectContent
from app.domain.compliance import Conclusion, ControlResult, ReportFingerprint
from app.domain.models import Evidence, StandardExecution
from app.presentation.compliance.outcome_tally import OutcomeTally
from app.presentation.compliance.report_grid_cell import ReportGridCell
from app.presentation.compliance.report_row import ReportRow
from app.presentation.compliance.standard_section import StandardSection
from app.presentation.evidence import EvidenceView, SourceLink


# These have no result to open: they are listed by project name.
WITHOUT_RESULT = (Conclusion.NOT_CHECKED, Conclusion.NOT_RUN, Conclusion.DOES_NOT_APPLY)


class WorkspaceReportPage:
    """A workspace report as its page shows it. Read from the report's
    written content alone, so a live report and a copy saved long ago look
    the same; runs and proofs link only while they still exist."""

    # More projects than this do not fit across a printed page: the details
    # below the grid still say everything.
    GRID_ON_PAPER = 12

    def __init__(self, content: dict):
        self.content = content
        self.name = content["name"]
        self.description = content["description"]
        self.workspace = content["workspace"]
        self.summary = content["summary"]
        self.scope = content["scope"]
        self.included = content["included"]
        self.generated_by = content["generated_by"]
        self.projects = content["scope"]["projects"]

    @cached_property
    def download(self) -> dict:
        """The report as its JSON file: the content with its fingerprint."""
        return ReportFingerprint.signed(self.content)

    @property
    def fingerprint(self) -> str:
        return self.download["fingerprint"]["value"]

    @property
    def history_days(self) -> int | None:
        return self.content["history_days"]

    @property
    def as_of(self) -> datetime:
        return datetime.fromisoformat(self.content["as_of"])

    @property
    def as_of_day(self) -> date | None:
        day = self.content["as_of_day"]
        return date.fromisoformat(day) if day else None

    @property
    def generated_at(self) -> datetime:
        return datetime.fromisoformat(self.content["generated_at"])

    @property
    def tallies(self) -> list[OutcomeTally]:
        return OutcomeTally.all_of(self.summary["conclusions"])

    @property
    def grid_fits_paper(self) -> bool:
        return len(self.projects) <= self.GRID_ON_PAPER

    @cached_property
    def _open_runs(self) -> set[str]:
        ids = [r["execution_id"] for r in self.content["results"] if r["execution_id"]]
        return {str(pk) for pk in StandardExecution.objects.filter(pk__in=ids).values_list("pk", flat=True)}

    @cached_property
    def _open_proofs(self) -> set[str]:
        return {
            str(pk) for pk in Evidence.objects.filter(execution__in=self._open_runs).values_list("pk", flat=True)
        }

    @cached_property
    def standards(self) -> list[StandardSection]:
        sections = {s["id"]: StandardSection(**s) for s in self.scope["standards"]}
        projects = {p["id"]: p for p in self.projects}
        listed = {(r["standard_id"], r["project_id"]) for r in self.content["results"]}
        for outcome in self.content["outcomes"]:
            section = sections[outcome["standard_id"]]
            conclusion = Conclusion(outcome["conclusion"])
            section.expected += conclusion is not Conclusion.DOES_NOT_APPLY
            section.met += conclusion.holds
            pair = (outcome["standard_id"], outcome["project_id"])
            anchor = section.anchor if conclusion in WITHOUT_RESULT else self._anchor(*pair)
            section.grid.append(
                ReportGridCell(projects[pair[1]]["name"], conclusion, anchor if pair in listed else "")
            )
        for result in self.content["results"]:
            self._list(sections[result["standard_id"]], projects[result["project_id"]], result)
        return list(sections.values())

    @property
    def listed(self) -> list[StandardSection]:
        """The standards with something listed, those not met first."""
        return sorted((s for s in self.standards if s.listed), key=lambda s: s.is_met or not s.expected)

    @staticmethod
    def _anchor(standard_id: str, project_id: str) -> str:
        return f"control-{standard_id}-{project_id}"

    def _list(self, section: StandardSection, project: dict, result: dict) -> None:
        control = ControlResult.from_dict(result)
        if control.conclusion in WITHOUT_RESULT:
            # not_checked, not_run or does_not_apply
            getattr(section, control.conclusion.value).append(project["name"])
            return
        written = ProjectContent.read(project)
        platform = written.get_platform_display()
        items = [EvidenceContent.read(item) for item in result.get("evidence_items", [])]
        section.rows.append(
            ReportRow(
                control,
                title=project["name"],
                anchor=self._anchor(result["standard_id"], result["project_id"]),
                evidence=[
                    EvidenceView(item, SourceLink.of(item, written), platform, str(item.pk) in self._open_proofs)
                    for item in items
                ],
                run_opens=control.execution_id in self._open_runs,
            )
        )
