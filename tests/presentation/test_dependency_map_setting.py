"""Workspace settings, Dependency map: admins change it and guess now in
place; members read it; the map's pages say how fresh it is."""
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from model_bakery import baker

from app.application.dependency_map import DependencyMapSettings

STORAGES = {"staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}}
QUEUE = "app.application.dependency_map.dependency_map_queue.DependencyMapQueue.enqueue"


@override_settings(STORAGES=STORAGES)
class DependencyMapSettingTests(TestCase):
    def _login(self, role="owner"):
        user = baker.make("app.User")
        self.tenant = baker.make("app.Tenant")
        baker.make("app.Membership", user=user, tenant=self.tenant, role=role)
        self.client.force_login(user)
        session = self.client.session
        session["active_tenant_id"] = str(self.tenant.id)
        session.save()
        self.project = baker.make(
            "app.Project", tenant=self.tenant, name="ledger-api", platform="github",
            deps_analyzed_at=timezone.now(), deps_commit_sha="c0ffee1234", deps_model="claude-large",
        )

    def test_the_section_shows_the_setting_and_each_projects_last_guess(self):
        self._login()
        body = self.client.get(reverse("tenant_settings")).content.decode()
        self.assertIn('id="section-dependency-map"', body)
        self.assertIn("Guess dependencies on a schedule", body)
        self.assertIn('value="daily" class="radio radio-xs radio-primary" checked', body)
        self.assertIn("Reasoning role (not set up)", body)
        self.assertIn("ledger-api", body)
        self.assertIn("c0ffee1", body)
        self.assertIn("claude-large", body)
        self.assertIn("Guess now", body)

    def test_an_admin_saves_a_custom_schedule_in_place(self):
        self._login()
        response = self.client.post(
            reverse("set_dependency_map"),
            {"enabled": "on", "preset": "custom", "schedule": "30 5 * * 1-5", "time_zone": "Europe/Madrid",
             "model": "role:code"},
            HTTP_HX_REQUEST="true",
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('id="dependency-map-setting"', response.content.decode())
        setting = DependencyMapSettings.of(self.tenant)
        self.assertEqual((setting.schedule, setting.time_zone, setting.llm_role), ("30 5 * * 1-5", "Europe/Madrid", "code"))

    def test_a_bad_cron_is_said_and_nothing_saved(self):
        self._login()
        response = self.client.post(
            reverse("set_dependency_map"), {"enabled": "on", "preset": "custom", "schedule": "nope"},
        )
        self.assertIn("not 1", response.content.decode())
        self.assertEqual(DependencyMapSettings.of(self.tenant).schedule, "0 3 * * *")

    def test_turning_it_off_disables_guess_now(self):
        self._login()
        self.client.post(reverse("set_dependency_map"), {"preset": "daily", "time_zone": "UTC"})
        self.assertFalse(DependencyMapSettings.of(self.tenant).enabled)
        with mock.patch(QUEUE) as enqueue:
            body = self.client.post(reverse("guess_dependency_map_now")).content.decode()
        enqueue.assert_not_called()
        self.assertIn("Dependency guessing is off", body)

    def test_guess_now_queues_every_project(self):
        self._login()
        with mock.patch(QUEUE) as enqueue:
            self.client.post(reverse("guess_dependency_map_now"))
        enqueue.assert_called_once_with(self.project.pk)

    def test_a_member_reads_but_cannot_change(self):
        self._login(role="member")
        body = self.client.get(reverse("tenant_settings")).content.decode()
        self.assertIn("Only workspace admins can change this.", body)
        with mock.patch(QUEUE) as enqueue:
            self.client.post(reverse("guess_dependency_map_now"))
            self.client.post(reverse("set_dependency_map"), {"preset": "hourly"})
        enqueue.assert_not_called()
        self.assertEqual(DependencyMapSettings.of(self.tenant).schedule, "0 3 * * *")

    def test_the_dashboard_map_says_how_fresh_it_is(self):
        self._login()
        body = self.client.get(reverse("dashboard")).content.decode()
        self.assertIn("data-map-freshness", body)
        self.assertIn("c0ffee1", body)
        self.assertIn("claude-large", body)
