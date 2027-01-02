"""The project compliance report page and its JSON."""
from django.test import TestCase
from django.urls import reverse
from model_bakery import baker

from app.domain.models import Evidence, Membership, ProjectStandard, StandardExecution
from app.domain.compliance import ReportFingerprint


class ProjectReportViewTests(TestCase):
    def setUp(self):
        self.user = baker.make("app.User")
        self.tenant = baker.make("app.Tenant", name="Acme")
        baker.make("app.Membership", user=self.user, tenant=self.tenant, role=Membership.Role.OWNER)
        self.project = baker.make(
            "app.Project", tenant=self.tenant, name="Shop", default_branch="main",
            platform="github", web_url="https://github.com/acme/shop", full_path="acme/shop",
        )
        self.docker = baker.make("app.Standard", tenant=self.tenant, name="Pinned images")
        self.license = baker.make("app.Standard", tenant=self.tenant, name="License file")
        ProjectStandard.objects.create(project=self.project, standard=self.docker)
        ProjectStandard.objects.create(project=self.project, standard=self.license)
        run = baker.make(
            StandardExecution, project=self.project, standard=self.docker, standard_name="Pinned images",
            status="failed", ref="main", message="Unpinned base image",
        )
        Evidence.objects.create(
            execution=run, kind="quote", supports="fail", path="Dockerfile", quote="FROM node:latest",
            start_line=1, end_line=1, revision="abc123", state="verified", claim="Base image is unpinned",
            observed="FROM node:latest", observed_start_line=1, observed_end_line=1,
        )
        self.client.force_login(self.user)
        session = self.client.session
        session["active_tenant_id"] = str(self.tenant.pk)
        session.save()

    def test_the_page_lists_every_attached_standard_with_its_evidence(self):
        response = self.client.get(reverse("project_report", args=[self.project.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Pinned images")
        self.assertContains(response, "License file")
        self.assertContains(response, "Not run yet")
        self.assertContains(response, "Base image is unpinned")
        evidence = Evidence.objects.get()
        self.assertContains(response, reverse("evidence_proof", args=[evidence.pk]))  # the lines in their file
        self.assertContains(response, "evidence_proof_modal")
        self.assertContains(response, response.context["fingerprint"])

    def test_the_json_carries_a_fingerprint_of_its_content(self):
        response = self.client.get(reverse("project_report_json", args=[self.project.pk]))
        data = response.json()
        fingerprint = data.pop("fingerprint")["value"]
        self.assertEqual(ReportFingerprint.of(data), fingerprint)
        self.assertEqual({c["standard"] for c in data["controls"]}, {"Pinned images", "License file"})
        docker = next(c for c in data["controls"] if c["standard"] == "Pinned images")
        self.assertEqual(docker["conclusion"], "fails")
        self.assertEqual(docker["evidence_items"][0]["verification"]["state"], "verified")

    def test_the_reader_picks_what_it_lists(self):
        ruby = baker.make("app.Standard", tenant=self.tenant, name="Ruby version", criteria={"languages": ["Ruby"]})
        ProjectStandard.objects.create(project=self.project, standard=ruby)
        url = reverse("project_report", args=[self.project.pk])
        # Languages not known yet: nothing says the standard is not for it.
        self.assertNotContains(self.client.get(url), "Does not apply")
        self.project.languages = ["Python"]
        self.project.save()

        self.assertContains(self.client.get(url), "Does not apply")
        short = self.client.get(url, {"show": "attention", "evidence": "0"})

        self.assertNotContains(short, "Ruby version")
        self.assertContains(short, "Unpinned base image")
        self.assertNotContains(short, "Base image is unpinned")
        self.assertContains(short, "2 of 2 standards")
        data = self.client.get(reverse("project_report_json", args=[self.project.pk]), {"show": "attention"}).json()
        self.assertEqual({c["standard"] for c in data["controls"]}, {"Pinned images", "License file"})

    def test_a_run_links_to_its_place_in_the_report(self):
        run = StandardExecution.objects.get()
        place = f"{reverse('project_report', args=[self.project.pk])}#control-{self.docker.pk}"
        self.assertContains(self.client.get(reverse("standard_execution_detail", args=[run.pk])), place)
        StandardExecution.objects.filter(pk=run.pk).update(ref="feature/x")
        self.assertNotContains(self.client.get(reverse("standard_execution_detail", args=[run.pk])), place)

    def test_another_workspace_cannot_read_it(self):
        other = baker.make("app.Project")
        self.assertEqual(self.client.get(reverse("project_report", args=[other.pk])).status_code, 404)
