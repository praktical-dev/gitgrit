"""An evidence item's proof: the span marked in the lines GitGrit read, a
link to the exact span, and the whole file read again on request."""
from unittest import mock

from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from model_bakery import baker

from app.domain.evidence import TextSpan
from app.domain.models import Evidence, Membership
from app.presentation.evidence import HighlightedLines, SourceLink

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
