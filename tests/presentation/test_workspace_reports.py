"""The reports a workspace keeps: picking, reading and saving them."""
import json
import re
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from model_bakery import baker

from app.application.evidence import FileListings
from app.domain.compliance import ReportFingerprint
from app.domain.models import (
    Evidence, FileListing, Membership, Project, ProjectStandard, Report, ReportCopy, ReportCopyIsFinal, StandardExecution,
)

MONTH_AGO = timezone.now() - timedelta(days=30)


class WorkspaceReportTests(TestCase):
    def setUp(self):
        self.user = baker.make("app.User", time_zone="Europe/Madrid")
        self.tenant = baker.make("app.Tenant", name="Acme")
        baker.make("app.Membership", user=self.user, tenant=self.tenant, role=Membership.Role.MAINTAINER)
        self.soc2 = baker.make("app.StandardLabel", tenant=self.tenant, name="soc2")
        self.pinned = self.standard("Pinned images", self.soc2)
        self.license = self.standard("License file")
        self.stack = baker.make("app.Stack", tenant=self.tenant, name="Payments")
        self.shop = self.project("Shop", self.stack)
        self.auth = self.project("Auth")
        self.attach(self.shop, self.pinned)
        self.client.force_login(self.user)
        session = self.client.session
        session["active_tenant_id"] = str(self.tenant.pk)
        session.save()

    def standard(self, name, *labels):
        standard = baker.make("app.Standard", tenant=self.tenant, name=name)
        standard.labels.set(labels)
        return standard

    def project(self, name, *stacks):
        project = baker.make(
            "app.Project", tenant=self.tenant, name=name, default_branch="main", platform="github",
            web_url=f"https://github.com/acme/{name.lower()}", full_path=f"acme/{name.lower()}",
        )
        Project.objects.filter(pk=project.pk).update(created_at=MONTH_AGO)
        for stack in stacks:
            baker.make("app.ProjectStack", project=project, stack=stack)
        return project

    def attach(self, project, standard):
        attachment = ProjectStandard.objects.create(project=project, standard=standard)
        ProjectStandard.objects.filter(pk=attachment.pk).update(created_at=MONTH_AGO)

    def run_of(self, project, standard, status, days_ago=0, ref="main"):
        run = baker.make(
            StandardExecution, project=project, standard=standard, standard_name=standard.name,
            status=status, ref=ref, message=f"{status} {days_ago} days ago",
        )
        StandardExecution.objects.filter(pk=run.pk).update(created_at=timezone.now() - timedelta(days=days_ago))
        Evidence.objects.create(
            execution=run, kind="quote", supports="pass", path="Dockerfile", quote="FROM node:20", start_line=1,
            end_line=1, revision="abc", state="verified", claim=f"Claim from {days_ago} days ago",
            observed="FROM node:20", observed_start_line=1, observed_end_line=1,
        )
        return run

    def report(self, **picks):
        report = baker.make(Report, tenant=self.tenant, name="SOC 2", all_projects=picks.get("all_projects", False))
        for name in ("labels", "standards", "stacks", "projects"):
            getattr(report, name).set(picks.get(name, []))
        return report

    def open(self, report, **choices):
        return self.client.get(reverse("report_detail", args=[report.pk]), choices)

    def day(self, days_ago):
        return (self.user.user_time_zone.local(timezone.now()) - timedelta(days=days_ago)).date().isoformat()

    def outcomes(self, response):
        page = response.context["page"]
        return {(s.name, c.project): c.conclusion.value for s in page.standards for c in s.grid}

    def test_creating_one_by_label_and_stack(self):
        self.assertContains(self.client.get(reverse("create_report")), "soc2 · 1")
        response = self.client.post(reverse("create_report"), {
            "name": "SOC 2", "labels": [self.soc2.pk], "projects_from": "picked", "stacks": [self.stack.pk],
        })
        report = Report.objects.get()
        self.assertRedirects(response, reverse("report_detail", args=[report.pk]))
        self.assertEqual(report.created_by, self.user)
        self.assertContains(self.client.get(reverse("report_list")), "SOC 2")

    def test_it_needs_a_name_standards_and_projects(self):
        response = self.client.post(reverse("create_report"), {"projects_from": "picked"})
        self.assertContains(response, "Give the report a name.")
        self.assertContains(response, "Pick at least one label or standard.")
        self.assertContains(response, "Pick at least one stack or project")
        self.assertFalse(Report.objects.exists())

    def test_picks_of_another_workspace_are_refused(self):
        other = baker.make("app.Standard")
        self.client.post(reverse("create_report"), {"name": "X", "standards": [other.pk], "projects_from": "all"})
        self.assertFalse(Report.objects.exists())

    def test_the_form_says_what_the_picks_cover(self):
        response = self.client.post(reverse("report_coverage"), {"labels": [self.soc2.pk], "projects_from": "all"})
        self.assertContains(response, "1 of 2 checks will show as gaps")
        self.assertContains(response, "Auth")
        self.assertContains(self.client.post(reverse("report_coverage"), {}), "Pick a label or standards")

    def test_labels_and_stacks_stay_live_and_hand_picks_stay_fixed(self):
        report = self.report(labels=[self.soc2], stacks=[self.stack], projects=[self.auth])
        self.assertEqual(len(self.outcomes(self.open(report))), 2)
        self.standard("Backups", self.soc2)
        self.project("Ledger", self.stack)
        self.project("Unrelated")
        names = self.outcomes(self.open(report))
        self.assertEqual({s for s, _ in names}, {"Pinned images", "Backups"})
        self.assertEqual({p for _, p in names}, {"Shop", "Auth", "Ledger"})

    def test_an_unattached_standard_is_a_gap_even_with_an_old_result(self):
        self.run_of(self.shop, self.pinned, "passed")
        self.run_of(self.auth, self.pinned, "passed")
        response = self.open(self.report(labels=[self.soc2], all_projects=True))
        self.assertEqual(
            self.outcomes(response),
            {("Pinned images", "Shop"): "holds", ("Pinned images", "Auth"): "not_checked"},
        )
        self.assertContains(response, "0 of 1 standard met on every project")
        self.assertContains(response, "the standard is not attached there")
        self.assertContains(response, "Claim from 0 days ago")

    def test_a_past_day_reads_the_results_saved_by_then(self):
        self.run_of(self.shop, self.pinned, "failed", days_ago=9)
        self.run_of(self.shop, self.pinned, "passed", days_ago=3)
        self.run_of(self.shop, self.pinned, "failed", days_ago=2, ref="feature/x")
        report = self.report(labels=[self.soc2], projects=[self.shop])
        pair = ("Pinned images", "Shop")
        for days_ago, expected in ((0, "holds"), (2, "holds"), (5, "fails"), (20, "not_run")):
            response = self.open(report, date=self.day(days_ago))
            self.assertEqual(self.outcomes(response)[pair], expected, days_ago)
        self.assertContains(self.open(report, date=self.day(5)), "Claim from 9 days ago")
        self.assertContains(self.open(report, date=self.day(20)), "No result by then")

    def test_projects_added_later_are_left_out_of_a_past_day(self):
        Project.objects.filter(pk=self.auth.pk).update(created_at=timezone.now())
        response = self.open(self.report(labels=[self.soc2], all_projects=True), date=self.day(5))
        self.assertEqual(list(self.outcomes(response)), [("Pinned images", "Shop")])
        self.assertContains(response, "1 project added to GitGrit after that day is left out")

    def test_a_past_day_says_when_results_may_have_been_deleted(self):
        self.tenant.limited = True
        self.tenant.save()
        response = self.open(self.report(labels=[self.soc2], all_projects=True), date=self.day(300))
        self.assertContains(response, "This workspace keeps 14 days of results")
        self.assertEqual(response.context["choices"]["date"], self.day(14))

    def test_a_copy_never_changes_and_outlives_what_it_is_about(self):
        run = self.run_of(self.shop, self.pinned, "passed")
        report = self.report(labels=[self.soc2], projects=[self.shop])
        response = self.client.post(reverse("save_report_copy", args=[report.pk]), {"show": "all", "evidence": "1"})
        copy = ReportCopy.objects.get()
        url = reverse("report_copy", args=[report.pk, copy.pk])
        self.assertRedirects(response, url)
        proof = reverse("evidence_proof", args=[run.evidence.get().pk])
        self.assertContains(self.client.get(url), proof)

        self.shop.delete()
        self.pinned.labels.clear()
        report.name = "Renamed"
        report.save()
        page = self.client.get(url)
        self.assertContains(page, "SOC 2")
        self.assertContains(page, "Claim from 0 days ago")
        self.assertContains(page, "FROM node:20")
        self.assertContains(page, "https://github.com/acme/shop/blob/abc/Dockerfile")
        self.assertNotContains(page, proof)
        self.assertNotContains(page, reverse("standard_execution_detail", args=[run.pk]))
        self.assertContains(page, copy.fingerprint)
        with self.assertRaises(ReportCopyIsFinal):
            copy.save()

    def test_a_copy_keeps_the_files_an_absent_check_looked_through(self):
        run = self.run_of(self.shop, self.pinned, "failed")
        listing = FileListing.objects.create(tenant=self.tenant, sha256="a" * 64, total=1, paths="README.md")
        FileListing.objects.update(created_at=MONTH_AGO)
        run.evidence.update(kind="file_absent", path="LICENSE", note="None of the 1 files matches.", listing=listing)
        report = self.report(labels=[self.soc2], projects=[self.shop])
        self.client.post(reverse("save_report_copy", args=[report.pk]))
        copy = ReportCopy.objects.get()
        item = copy.content["results"][0]["evidence_items"][0]
        self.assertEqual(
            item["verification"]["files_checked"], {"id": str(listing.pk), "count": 1, "sha256": "a" * 64}
        )
        self.shop.delete()
        self.assertEqual(FileListings.drop_unused(), 0)
        url = reverse("evidence_files", args=[listing.pk])
        self.assertContains(self.client.get(reverse("report_copy", args=[report.pk, copy.pk])), url)
        self.assertContains(self.client.get(url), "README.md")
        copy.delete()
        self.assertEqual(FileListings.drop_unused(), 1)

    def test_the_download_matches_its_fingerprint(self):
        self.run_of(self.shop, self.pinned, "passed")
        report = self.report(labels=[self.soc2], all_projects=True)
        self.client.post(reverse("save_report_copy", args=[report.pk]), {"date": self.day(0)})
        copy = ReportCopy.objects.get()
        for response in (self.open(report), self.client.get(reverse("report_copy", args=[report.pk, copy.pk]))):
            html = response.content.decode()
            data = json.loads(re.search(r'<script id="report-json"[^>]*>(.*?)</script>', html, re.S)[1])
            value = data.pop("fingerprint")["value"]
            self.assertEqual(ReportFingerprint.of(data), value)
            self.assertIn(value, html)

    def test_a_copy_keeps_the_day_and_choices_picked(self):
        self.run_of(self.shop, self.pinned, "passed", days_ago=9)
        report = self.report(labels=[self.soc2], all_projects=True)
        self.client.post(
            reverse("save_report_copy", args=[report.pk]),
            {"date": self.day(5), "show": "attention", "evidence": "0"},
        )
        copy = ReportCopy.objects.get()
        self.assertEqual(copy.as_of_day.isoformat(), self.day(5))
        self.assertEqual(copy.content["included"], {"results": "attention", "listed": 1, "evidence": False})

    def test_editing_and_deleting(self):
        report = self.report(labels=[self.soc2], stacks=[self.stack])
        self.assertContains(self.client.get(reverse("edit_report", args=[report.pk])), "Edit report")
        self.client.post(reverse("edit_report", args=[report.pk]), {
            "name": "ISO", "standards": [self.license.pk], "projects_from": "all", "stacks": [self.stack.pk],
        })
        report.refresh_from_db()
        self.assertEqual((report.name, report.all_projects, report.labels.count(), report.stacks.count()), ("ISO", True, 0, 0))
        self.client.post(reverse("delete_report", args=[report.pk]))
        self.assertFalse(Report.objects.exists())

    def test_another_workspace_cannot_reach_it(self):
        other = baker.make(Report, name="Theirs")
        copy = ReportCopy.objects.create(report=other, as_of=timezone.now(), content={}, fingerprint="x")
        for name, args in (("report_detail", [other.pk]), ("edit_report", [other.pk]), ("report_copy", [other.pk, copy.pk])):
            self.assertEqual(self.client.get(reverse(name, args=args)).status_code, 404)
        for name, args in (
            ("delete_report", [other.pk]), ("save_report_copy", [other.pk]), ("delete_report_copy", [other.pk, copy.pk]),
        ):
            self.assertEqual(self.client.post(reverse(name, args=args)).status_code, 404)
        self.assertNotContains(self.client.get(reverse("report_list")), "Theirs")
