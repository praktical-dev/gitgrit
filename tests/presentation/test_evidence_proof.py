"""An evidence item's proof: the span marked in the lines GitGrit read, a
link to the exact span, and the whole file read again on request."""
import re
from unittest import mock

from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from model_bakery import baker

from app.domain.evidence import SourceUnreadable, TextSpan
from app.domain.models import Evidence, FileListing, Membership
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


class EvidenceCardTests(TestCase):
    """What an item's card offers: only what opens something looks like it."""

    def setUp(self):
        user = baker.make("app.User")
        self.tenant = baker.make("app.Tenant")
        baker.make("app.Membership", user=user, tenant=self.tenant, role=Membership.Role.OWNER)
        self.client.force_login(user)
        session = self.client.session
        session["active_tenant_id"] = str(self.tenant.pk)
        session.save()
        self.git = dict(platform="github", web_url="https://github.com/acme/shop", full_path="acme/shop")

    def evidence(self, project, **fields):
        project = baker.make("app.Project", tenant=self.tenant, **project)
        run = baker.make("app.StandardExecution", project=project, standard_name="Pinned images", status="failed")
        return Evidence.objects.create(
            execution=run, **{"supports": "fail", "revision": "abc123", "state": "verified", **fields}
        )

    def quote(self, project, **fields):
        return self.evidence(project, **{
            "kind": "quote", "path": "Dockerfile", "quote": "node:latest", "start_line": 1, "end_line": 1,
            "start_column": 6, "end_column": 17, "observed": "FROM node:latest AS build", "observed_start_line": 1,
            "observed_end_line": 1, "observed_start_column": 6, "observed_end_column": 17, **fields,
        })

    def card(self, evidence):
        html = self.client.get(reverse("standard_execution_detail", args=[evidence.execution_id])).content.decode()
        return re.search(r"<li [^>]*data-evidence-item>.*?\n    </li>", html, re.S)[0]

    def test_quoted_lines_open_in_their_file_from_a_real_button(self):
        evidence = self.quote(self.git)
        card = self.card(evidence)
        self.assertRegex(card, rf'<button[^>]*hx-get="{reverse("evidence_proof", args=[evidence.pk])}"[^>]*>Show in file</button>')
        self.assertIn('href="https://github.com/acme/shop/blob/abc123/Dockerfile#L1C6-L1C17"', card)
        self.assertIn('title="From line 1, column 6 to line 1, column 17 on GitHub"', card)
        self.assertNotIn("View proof", card)

    def test_a_quote_that_could_not_be_read_has_no_file_to_show(self):
        self.assertNotIn("Show in file", self.card(self.quote(self.git, state="unverifiable", observed="")))

    def test_an_uploaded_builds_locations_open_in_gitgrit(self):
        evidence = self.quote({"platform": "artifact"})
        self.assertIn(f'href="{reverse("evidence_file", args=[evidence.pk])}"', self.card(evidence))

    def test_a_present_file_links_straight_to_it(self):
        card = self.card(self.evidence(self.git, kind="file_present", supports="pass", path="LICENSE", observed="LICENSE"))
        self.assertIn('href="https://github.com/acme/shop/blob/abc123/LICENSE"', card)
        self.assertNotIn("<button", card)

    def test_each_file_a_glob_matched_links_to_itself(self):
        fields = dict(kind="file_present", supports="pass", path="ci/*.yml", observed="ci/a.yml\nci/b.yml")
        self.assertIn('href="https://github.com/acme/shop/blob/abc123/ci/b.yml"', self.card(self.evidence(self.git, **fields)))
        uploaded = self.evidence({"platform": "artifact"}, **fields)
        url = reverse("evidence_file", args=[uploaded.pk])
        self.assertIn(f'href="{url}?path=ci%2Fb.yml"', self.card(uploaded))
        with mock.patch("app.application.evidence.evidence_file.EvidenceFile._text", return_value=FILE):
            self.assertContains(self.client.get(url, {"path": "ci/b.yml"}), "ci/b.yml")
        # Only files the evidence names.
        self.assertEqual(self.client.get(url, {"path": "secrets.env"}).status_code, 404)

    def test_an_absent_file_unfolds_to_the_files_looked_through(self):
        listing = FileListing.objects.create(tenant=self.tenant, sha256="a" * 64, total=3, paths="README.md\napp.py")
        note = "None of the 3 files matches CODEOWNERS."
        evidence = self.evidence(self.git, kind="file_absent", path="CODEOWNERS", note=note, listing=listing)
        card = self.card(evidence)
        url = reverse("evidence_files", args=[listing.pk])
        self.assertIn(f'<details class="group/files mt-2 text-xs" hx-get="{url}"', card)
        self.assertNotIn("<a ", card)  # nothing to open: the file is not there
        files = self.client.get(url)
        self.assertContains(files, "README.md\napp.py")
        self.assertContains(files, "The first 2 of 3 files")

    def test_an_absent_file_of_an_older_run_just_says_so(self):
        card = self.card(self.evidence(self.git, kind="file_absent", path="CODEOWNERS", note="None of the 3 files matches."))
        self.assertIn("None of the 3 files matches.", card)
        self.assertNotIn("<details", card)

    def test_another_workspaces_files_stay_theirs(self):
        listing = FileListing.objects.create(tenant=baker.make("app.Tenant"), sha256="a" * 64, total=1, paths="x")
        self.assertEqual(self.client.get(reverse("evidence_files", args=[listing.pk])).status_code, 404)

    def test_the_lines_kept_still_show_when_the_file_cannot_be_read(self):
        evidence = self.quote(self.git)
        with mock.patch(
            "app.application.evidence.evidence_file.EvidenceFile._text", side_effect=SourceUnreadable("Too big.")
        ):
            response = self.client.get(reverse("evidence_file", args=[evidence.pk]), HTTP_HX_REQUEST="true")
        self.assertContains(response, "Too big.")
        self.assertContains(response, "node:latest</mark>")
