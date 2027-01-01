"""Workspace reports: chosen standards on chosen projects, as of a moment
(``app.domain.compliance``, rules 6 to 9)."""
from datetime import date, datetime, timezone

from django.test import SimpleTestCase

from app.domain.compliance import (
    Conclusion, ControlResult, ReportCell, ReportFingerprint, ReportMoment, ReportSelection, WorkspaceReport,
)
from app.domain.evidence import EvidenceSummary
from app.domain.importance import Importance

NOW = datetime(2026, 12, 20, 23, 30, tzinfo=timezone.utc)


def cell(standard, project, status=None, attached=True, applies=True, verified=1):
    control = ControlResult(
        standard_id=standard, standard_name=standard, importance=Importance.MAJOR if attached else None,
        status=status, score=50 if status else None, message="", ran_at=NOW if status else None, revision="abc",
        standard_version=1, evidence=EvidenceSummary(verified=verified if status else 0),
        applies=applies, attached=attached,
    )
    return ReportCell(project, control, [{"claim": "x"}] if status else [])


def report(*cells, **choices):
    return WorkspaceReport(
        name="SOC 2", description="", workspace="Acme", scope={"standards": [], "projects": []},
        moment=ReportMoment.now(NOW), generated_at=NOW, generated_by="dana", cells=cells, **choices,
    )


class WorkspaceReportTests(SimpleTestCase):
    def test_an_unattached_standard_is_not_checked_and_a_gap(self):
        built = report(cell("license", "shop", "passed"), cell("license", "auth", attached=False))
        self.assertEqual(built.cells[1].control.conclusion, Conclusion.NOT_CHECKED)
        self.assertEqual(
            (built.summary["checks"], built.summary["met"], built.summary["gaps"]), (2, 1, 1)
        )
        self.assertEqual(built.standards_met, (0, 1))

    def test_a_standard_for_other_languages_is_no_gap_even_unattached(self):
        built = report(
            cell("ruby", "shop", attached=False, applies=False), cell("license", "shop", "passed"),
            cell("license", "auth", attached=False, applies=False),
        )
        self.assertEqual((built.applicable, built.summary["gaps"]), (1, 0))
        self.assertEqual(built.standards_met, (1, 1))

    def test_a_shorter_report_still_counts_everything(self):
        built = report(
            cell("license", "shop", "passed"), cell("license", "auth", attached=False),
            selection=ReportSelection.ATTENTION, with_evidence=False,
        )
        content = built.content()
        self.assertEqual([r["conclusion"] for r in content["results"]], ["not_checked"])
        self.assertEqual(len(content["outcomes"]), 2)
        self.assertEqual(content["summary"]["checks"], 2)
        self.assertEqual(content["included"], {"results": "attention", "listed": 1, "evidence": False})
        self.assertNotIn("evidence_items", content["results"][0])

    def test_the_fingerprint_covers_the_content(self):
        signed = report(cell("license", "shop", "passed")).to_dict()
        value = signed.pop("fingerprint")["value"]
        self.assertEqual(ReportFingerprint.of(signed), value)

    def test_a_result_reads_back_as_it_was_written(self):
        for written in (
            cell("a", "shop", "failed"), cell("a", "shop"), cell("a", "shop", attached=False),
            cell("a", "shop", applies=False),
        ):
            read = ControlResult.from_dict(written.control.to_dict())
            self.assertEqual(read.to_dict(), written.control.to_dict())
            self.assertEqual(read.conclusion, written.control.conclusion)


class ReportMomentTests(SimpleTestCase):
    def test_a_past_day_ends_in_the_readers_time_zone(self):
        moment = ReportMoment.parse("2026-12-01", "Europe/Madrid", NOW)
        self.assertEqual(moment.day, date(2026, 12, 1))
        self.assertEqual(moment.at.astimezone(timezone.utc), datetime(2026, 12, 1, 22, 59, 59, tzinfo=timezone.utc))

    def test_today_later_and_nonsense_mean_now(self):
        # 23:30 UTC on the 20th is already the 21st in Madrid.
        for text in ("2026-12-21", "2027-05-01", "yesterday", "", None):
            self.assertFalse(ReportMoment.parse(text, "Europe/Madrid", NOW).is_past, text)
        self.assertTrue(ReportMoment.parse("2026-12-20", "Europe/Madrid", NOW).is_past)

    def test_a_day_before_the_kept_history_is_its_first_day(self):
        self.assertEqual(ReportMoment.parse("2026-01-01", "", NOW, 14).day, date(2026, 12, 6))
        self.assertEqual(ReportMoment.parse("2026-01-01", "", NOW).day, date(2026, 1, 1))
