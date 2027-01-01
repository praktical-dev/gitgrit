"""Compliance reports: conclusions weigh a result with its evidence
(``app.domain.compliance``)."""
import json
from datetime import datetime, timezone

from django.test import SimpleTestCase

from app.domain.compliance import ComplianceReport, Conclusion, ControlResult, ReportFingerprint, ReportSelection
from app.domain.evidence import EvidenceStanding, EvidenceSummary
from app.domain.importance import Importance

WHEN = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)
VERIFIED = EvidenceSummary(verified=2)
NONE = EvidenceSummary()


def control(name, status, evidence=VERIFIED, importance=Importance.MAJOR, applies=True):
    return ControlResult(
        standard_id=name, standard_name=name, importance=importance, status=status,
        score=100 if status == "passed" else 0, message="", ran_at=WHEN if status else None,
        revision="abc", standard_version=1, evidence=evidence, applies=applies,
    )


class ConclusionTests(SimpleTestCase):
    def test_conclusions(self):
        cases = [
            (None, EvidenceStanding.UNSUPPORTED, Conclusion.NOT_RUN),
            ("passed", EvidenceStanding.VERIFIED, Conclusion.HOLDS),
            ("passed", EvidenceStanding.PARTIAL, Conclusion.HOLDS_UNVERIFIED),
            ("passed", EvidenceStanding.UNSUPPORTED, Conclusion.HOLDS_UNVERIFIED),
            ("passed", EvidenceStanding.CONTESTED, Conclusion.CONTESTED),
            ("failed", EvidenceStanding.CONTESTED, Conclusion.CONTESTED),
            ("failed", EvidenceStanding.VERIFIED, Conclusion.FAILS),
            ("error", EvidenceStanding.UNSUPPORTED, Conclusion.ERROR),
        ]
        for status, standing, expected in cases:
            self.assertEqual(Conclusion.of(status, standing), expected, (status, standing))

    def test_only_passes_hold(self):
        self.assertEqual({c for c in Conclusion if c.holds}, {Conclusion.HOLDS, Conclusion.HOLDS_UNVERIFIED})


class ComplianceReportTests(SimpleTestCase):
    def report(self, *controls, **choices):
        return ComplianceReport(
            project={"name": "shop"}, generated_at=WHEN, generated_by="dana", controls=tuple(controls),
            evidence={c.standard_name: [{"claim": c.standard_name}] for c in controls}, **choices,
        )

    def test_a_standard_for_other_languages_is_no_exception(self):
        report = self.report(control("python", None, evidence=NONE, applies=False), control("readme", "passed"))
        self.assertEqual(report.exceptions, [])
        self.assertEqual(report.counts["does_not_apply"], 1)
        self.assertEqual(report.applicable, 1)
        self.assertEqual([r.standard_name for r in report.rows], ["readme", "python"])

    def test_a_result_counts_even_when_the_languages_changed_since(self):
        self.assertEqual(control("python", "failed", applies=False).conclusion, Conclusion.FAILS)

    def test_listing_what_needs_attention_keeps_the_whole_summary(self):
        controls = (control("readme", "passed"), control("docker", "failed"))
        everything = self.report(*controls).to_dict()
        short = self.report(*controls, selection=ReportSelection.ATTENTION).to_dict()
        self.assertEqual([c["standard"] for c in short["controls"]], ["docker"])
        self.assertEqual(short["summary"], everything["summary"])
        self.assertEqual(short["included"], {"results": "attention", "listed": 1, "evidence": True})
        self.assertNotEqual(short["fingerprint"], everything["fingerprint"])

    def test_evidence_can_be_left_out(self):
        row = self.report(control("docker", "failed"), with_evidence=False).to_dict()["controls"][0]
        self.assertNotIn("evidence_items", row)
        self.assertEqual(row["evidence"]["verified"], 2)

    def test_an_unknown_selection_lists_everything(self):
        self.assertIs(ReportSelection.parse("nonsense"), ReportSelection.ALL)
        self.assertIs(ReportSelection.parse(None), ReportSelection.ALL)
        self.assertIs(ReportSelection.parse("attention"), ReportSelection.ATTENTION)

    def test_every_attached_standard_is_a_row_worst_first(self):
        report = self.report(
            control("readme", "passed"),
            control("license", None),
            control("docker", "failed"),
            control("secrets", "failed", importance=Importance.REQUIRED),
            control("ci", "passed", evidence=EvidenceSummary(verified=1, mismatched=1)),
        )
        self.assertEqual([r.standard_name for r in report.rows], ["secrets", "docker", "ci", "license", "readme"])
        self.assertEqual([r.standard_name for r in report.exceptions], ["secrets", "docker", "ci", "license"])
        self.assertEqual(report.holding, 1)
        self.assertEqual(report.counts["fails"], 2)
        self.assertEqual(report.evidence_totals, {"total": 10, "verified": 9, "mismatched": 1, "unverifiable": 0})

    def test_fingerprint_is_the_hash_of_the_canonical_content(self):
        report = self.report(control("readme", "passed"), control("ci", None, evidence=NONE))
        data = report.to_dict()
        self.assertEqual(data["fingerprint"]["value"], ReportFingerprint.of(report.content()))
        self.assertEqual(data["controls"][0]["status"], "not_run")
        # The JSON a reader downloads hashes back to the fingerprint.
        downloaded = json.loads(json.dumps(data, indent=2))
        del downloaded["fingerprint"]
        self.assertEqual(ReportFingerprint.of(downloaded), report.fingerprint)

    def test_any_change_changes_the_fingerprint(self):
        a = self.report(control("readme", "passed"))
        b = self.report(control("readme", "failed"))
        self.assertNotEqual(a.fingerprint, b.fingerprint)
