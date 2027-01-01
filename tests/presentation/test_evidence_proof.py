"""An evidence item's proof: the span marked in the lines GitGrit read, a
link to the exact span, and the whole file read again on request."""
from unittest import mock

from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from model_bakery import baker

from app.domain.evidence import TextSpan
from app.domain.models import Evidence, Membership
from app.presentation.evidence import GlobLabel, HighlightedLines, SourceLink

FILE = "FROM node:latest AS build\nWORKDIR /app\n"


class HighlightedLinesTests(SimpleTestCase):
    def test_marks_the_span_from_cursor_to_cursor(self):
        rows = HighlightedLines.of("a = 1\nFROM node:latest AS build\nb = 2", 4, TextSpan(5, 6, 5, 17))
        self.assertFalse(rows[0].in_span)
        self.assertEqual((rows[1].number, rows[1].before, rows[1].marked, rows[1].after),
                         (5, "FROM ", "node:latest", " AS build"))

    def test_a_span_across_lines(self):
        rows = HighlightedLines.of("one\ntwo\nthree", 1, TextSpan(1, 2, 3, 3))
        self.assertEqual([r.marked for r in rows], ["ne", "two", "th"])

    def test_preview_keeps_the_span_and_a_line_each_side(self):
        rows = HighlightedLines.of("\n".join(str(n) for n in range(1, 13)), 1, TextSpan(6, 1, 6, 2))
        self.assertEqual([r.number for r in HighlightedLines.around(rows)], [5, 6, 7])


class GlobLabelTests(SimpleTestCase):
    def test_a_case_blind_glob_reads_as_a_name(self):
        self.assertEqual(GlobLabel.of("[Ll][Ii][Cc]*"), "LIC* (any case)")

    def test_other_paths_stay_as_they_are(self):
        for path in ("Dockerfile:1:6-1:17", "README*", "app/[id]/page.tsx", "v[0-9]*", "[ab]c"):
            self.assertEqual(GlobLabel.of(path), path)


class EvidenceProofViewTests(TestCase):
    def setUp(self):
        user = baker.make("app.User")
        tenant = baker.make("app.Tenant")
        baker.make("app.Membership", user=user, tenant=tenant, role=Membership.Role.OWNER)
        self.project = baker.make(
            "app.Project", tenant=tenant, platform="github", web_url="https://github.com/acme/shop",
            full_path="acme/shop",
        )
        run = baker.make("app.StandardExecution", project=self.project, standard_name="Pinned images")
        self.evidence = Evidence.objects.create(
            execution=run, kind="quote", supports="fail", path="Dockerfile", quote="node:latest",
            start_line=1, end_line=1, start_column=6, end_column=17, revision="abc123", state="verified",
            claim="Base image is unpinned", observed="FROM node:latest AS build", observed_start_line=1,
            observed_end_line=1, observed_start_column=6, observed_end_column=17,
            context="FROM node:latest AS build\nWORKDIR /app", context_start_line=1,
            content_sha256="0" * 64,
        )
        self.client.force_login(user)
        session = self.client.session
        session["active_tenant_id"] = str(tenant.pk)
        session.save()

    def test_links_to_the_exact_span(self):
        self.assertEqual(
            SourceLink.of(self.evidence, self.project),
            "https://github.com/acme/shop/blob/abc123/Dockerfile#L1C6-L1C17",
        )
        self.assertEqual(self.evidence.location, "Dockerfile:1:6-1:17")
        self.assertEqual(self.evidence.cursor, "Dockerfile:1:6")

    def test_the_proof_marks_the_span_in_its_lines(self):
        response = self.client.get(reverse("evidence_proof", args=[self.evidence.pk]), HTTP_HX_REQUEST="true")
        self.assertTemplateUsed(response, "partials/evidence_proof.html")
        self.assertContains(response, "node:latest</mark>")
        self.assertContains(response, "From line 1, column 6 to line 1, column 17")
        self.assertContains(response, "#L1C6-L1C17")

    def test_the_proof_is_a_page_of_its_own_too(self):
        response = self.client.get(reverse("evidence_proof", args=[self.evidence.pk]))
        self.assertTemplateUsed(response, "pages/evidence_proof.html")

    def test_the_whole_file_says_whether_it_is_still_the_verified_one(self):
        with mock.patch("app.application.evidence.evidence_file.EvidenceFile._text", return_value=FILE):
            response = self.client.get(reverse("evidence_file", args=[self.evidence.pk]))
        self.assertContains(response, "node:latest</mark>")
        self.assertContains(response, "no longer matches")

    def test_another_workspace_cannot_see_it(self):
        other = baker.make("app.Evidence", execution=baker.make("app.StandardExecution"), kind="quote",
                           supports="fail", path="x")
        self.assertEqual(self.client.get(reverse("evidence_proof", args=[other.pk])).status_code, 404)


class EvidenceLocationLinkTests(TestCase):
    """In the list, an item's location opens the file there: on the Git
    platform at the span, or, for uploaded builds, the whole file in the
    proof."""

    def setUp(self):
        user = baker.make("app.User")
        self.tenant = baker.make("app.Tenant")
        baker.make("app.Membership", user=user, tenant=self.tenant, role=Membership.Role.OWNER)
        self.client.force_login(user)
        session = self.client.session
        session["active_tenant_id"] = str(self.tenant.pk)
        session.save()

    def run_with_quote(self, **project):
        project = baker.make("app.Project", tenant=self.tenant, **project)
        run = baker.make("app.StandardExecution", project=project, standard_name="Pinned images", status="failed")
        evidence = Evidence.objects.create(
            execution=run, kind="quote", supports="fail", path="Dockerfile", quote="node:latest",
            start_line=1, end_line=1, start_column=6, end_column=17, revision="abc123", state="verified",
            observed="FROM node:latest AS build", observed_start_line=1, observed_end_line=1,
            observed_start_column=6, observed_end_column=17,
        )
        return run, evidence

    def page(self, run):
        return self.client.get(reverse("standard_execution_detail", args=[run.pk]))

    def test_a_git_project_links_the_location_to_the_span_on_its_platform(self):
        run, _ = self.run_with_quote(platform="github", web_url="https://github.com/acme/shop", full_path="acme/shop")

        response = self.page(run)

        self.assertContains(response, 'href="https://github.com/acme/shop/blob/abc123/Dockerfile#L1C6-L1C17"')
        self.assertContains(response, 'title="From line 1, column 6 to line 1, column 17 on GitHub"')
        self.assertNotContains(response, "data-evidence-file-link")

    def test_an_uploaded_build_opens_the_whole_file_in_the_proof(self):
        run, evidence = self.run_with_quote(platform="artifact")

        response = self.page(run)

        self.assertNotContains(response, "data-evidence-source-link")
        self.assertContains(response, f'{reverse("evidence_proof", args=[evidence.pk])}?file=1')

    def test_the_proof_opened_from_the_location_loads_the_whole_file(self):
        _, evidence = self.run_with_quote(platform="artifact")

        response = self.client.get(
            reverse("evidence_proof", args=[evidence.pk]) + "?file=1", HTTP_HX_REQUEST="true"
        )

        self.assertContains(response, f'hx-get="{reverse("evidence_file", args=[evidence.pk])}" hx-trigger="load"')
