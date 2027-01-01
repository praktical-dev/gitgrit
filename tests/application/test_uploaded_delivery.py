"""A project of uploaded builds delivers what it uploads: each new version
on its default branch counts as a deployment, an upload asks for a recount,
and the Delivery tab shows the versions, or an empty state before the first."""
from datetime import timedelta
from unittest import mock

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from model_bakery import baker

from app.application import artifact_service
from app.application.delivery import DeliverySync, WorkspaceDelivery
from app.domain.delivery import DeploymentStrategy
from app.infrastructure.delivery import deployment_sources_for, repository_activity_for
from app.domain.models import ArtifactCommit
from app.models import DeliverySettings, Deployment
from app.presentation.delivery_settings_form import DeliverySettingsForm
from tests.infrastructure.test_archives import make_zip
from tests.support import defer_patch

BUILD_V1 = make_zip({"dist/index.html": b"<html>v1</html>"})
BUILD_V2 = make_zip({"dist/index.html": b"<html>v2</html>"})


def uploaded_project(tenant):
    return artifact_service.create_artifact_project(tenant, name="Storefront", external_id="ext-7").project


class UploadedVersionsSyncTests(TestCase):
    def setUp(self):
        self.project = uploaded_project(baker.make("app.Tenant"))

    def version(self, sha, branch=None, days_ago=0):
        commit = baker.make(
            ArtifactCommit, project=self.project, sha=sha, branch=branch or self.project.default_branch
        )
        ArtifactCommit.objects.filter(pk=commit.pk).update(created_at=timezone.now() - timedelta(days=days_ago))

    def sync(self):
        return DeliverySync(deployment_sources_for, repository_activity_for).run(self.project)

    def test_detection_counts_each_version_on_the_default_branch(self):
        self.version("a" * 40, days_ago=3)
        self.version("b" * 40)
        self.version("c" * 40, branch="feature/try")
        self.version("d" * 40, days_ago=200)

        settings = self.sync()

        self.assertEqual(settings.strategy_in_use, DeploymentStrategy.UPLOADS)
        self.assertEqual(settings.refresh_error, "")
        shipped = Deployment.objects.filter(project=self.project, strategy=DeploymentStrategy.UPLOADS)
        self.assertEqual(sorted(d.sha[0] for d in shipped), ["a", "b"])
        self.assertTrue(all(d.ref == self.project.default_branch and d.succeeded for d in shipped))

    def test_counting_again_records_each_version_once(self):
        self.version("a" * 40)

        self.sync()
        self.sync()

        self.assertEqual(Deployment.objects.filter(project=self.project).count(), 1)

    def test_uploads_never_make_the_dashboards_numbers_stale(self):
        self.version("a" * 40)
        self.sync()

        delivery = WorkspaceDelivery.for_workspace(self.project.tenant)

        self.assertEqual(delivery.synced, 1)
        self.assertEqual(delivery.synced_at, ())

    def test_a_git_strategy_says_it_needs_a_repository(self):
        DeliverySettings.objects.create(project=self.project, strategy=DeploymentStrategy.RELEASE_TAGS)

        settings = self.sync()

        self.assertIn("needs a Git repository", settings.refresh_error)


class UploadAsksForARecountTests(TestCase):
    def setUp(self):
        self.project = uploaded_project(baker.make("app.Tenant"))
        patcher = mock.patch("app.tasks.sync_delivery.configure")
        self.configure = patcher.start()
        self.addCleanup(patcher.stop)

    def upload(self, data):
        with defer_patch():
            artifact_service.upload_commit(self.project, data, author="platform")

    def test_a_new_version_asks_for_a_recount(self):
        self.upload(BUILD_V1)

        self.configure.return_value.defer.assert_called_once_with(project_id=str(self.project.pk))
        self.assertIsNotNone(DeliverySettings.objects.get(project=self.project).refresh_requested_at)

    def test_the_same_bytes_again_are_no_new_version(self):
        self.upload(BUILD_V1)
        self.upload(BUILD_V1)
        self.upload(BUILD_V2)

        self.assertEqual(self.configure.return_value.defer.call_count, 2)


class UploadedDeliverySettingsTests(TestCase):
    def test_uploaded_builds_choose_between_uploads_and_reports_only(self):
        project = uploaded_project(baker.make("app.Tenant"))
        settings, _ = DeliverySettings.objects.get_or_create(project=project)

        form = DeliverySettingsForm(instance=settings)

        self.assertEqual(
            [value for value, _ in form.fields["strategy"].choices],
            ["auto", "uploads", "reported"],
        )
        self.assertEqual(list(form.fields), ["strategy"])

    def test_a_git_project_cannot_count_uploads(self):
        settings = DeliverySettings.objects.create(project=baker.make("app.Project"))

        form = DeliverySettingsForm(instance=settings)

        self.assertNotIn("uploads", [value for value, _ in form.fields["strategy"].choices])
        self.assertFalse(DeliverySettingsForm({"strategy": "uploads"}, instance=settings).is_valid())

    def test_uploaded_builds_save_without_the_git_settings(self):
        project = uploaded_project(baker.make("app.Tenant"))
        settings, _ = DeliverySettings.objects.get_or_create(project=project)

        form = DeliverySettingsForm({"strategy": "reported"}, instance=settings)

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().strategy, "reported")


class UploadedDeliveryTabTests(TestCase):
    def setUp(self):
        user = baker.make("app.User")
        self.tenant = baker.make("app.Tenant")
        baker.make("app.Membership", user=user, tenant=self.tenant, role="member")
        self.client.force_login(user)
        session = self.client.session
        session["active_tenant_id"] = str(self.tenant.id)
        session.save()
        self.project = uploaded_project(self.tenant)
        patcher = mock.patch("app.tasks.sync_delivery.configure")
        patcher.start()
        self.addCleanup(patcher.stop)

    def tab(self):
        return self.client.get(reverse("project_delivery", args=[self.project.pk]))

    def test_before_the_first_version_it_shows_an_empty_state(self):
        DeliverySettings.objects.create(project=self.project, refreshed_at=timezone.now())

        response = self.tab()

        self.assertContains(response, "data-delivery-empty")
        self.assertContains(response, "No versions in the last 13 weeks")
        self.assertContains(response, "data-delivery-upload")
        self.assertNotContains(response, "data-pull-requests")

    def test_with_versions_it_lists_them_and_how_often_they_come(self):
        DeliverySettings.objects.create(
            project=self.project, detected_strategy=DeploymentStrategy.UPLOADS, refreshed_at=timezone.now()
        )
        sha = "ab12cd34" * 5
        baker.make(Deployment, project=self.project, strategy=DeploymentStrategy.UPLOADS, sha=sha,
                   external_id=sha, ref="main", deployed_at=timezone.now())

        response = self.tab()

        self.assertNotContains(response, "data-delivery-empty")
        self.assertContains(response, "Latest version")
        self.assertContains(response, "Uploaded versions")
        self.assertContains(response, "versions a week")
        self.assertContains(response, f'?sha={sha}"')
        self.assertNotContains(response, "data-lead-time")
        self.assertNotContains(response, "data-open-pull-requests")
