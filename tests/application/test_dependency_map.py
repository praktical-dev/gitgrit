"""A workspace's dependency-map guessing: its setting, the schedule, "Guess
now", and the job that guesses only when the default branch moved."""
from datetime import datetime, timedelta, timezone as dt_timezone
from unittest import mock

from django.test import TestCase
from django.utils import timezone
from model_bakery import baker

from app import tasks
from app.application.architecture.refresh import InferenceSummary
from app.application.dependency_map import (
    DependencyMapGuessing,
    DependencyMapScheduler,
    DependencyMapSettings,
    DependencyMapStatus,
    MapModel,
)
from app.domain.dependency_map import InvalidMapSetting, MapGuessingOff
from app.domain.models import DependencyMapSetting, Project
from app.domain.schedules import InvalidSchedule
from tests.support import head_commit_patch

A = "a" * 40
B = "b" * 40
QUEUE = "app.application.dependency_map.dependency_map_queue.DependencyMapQueue.enqueue"
INFER = "app.application.dependency_agent.infer_and_store"


def _summary():
    return InferenceSummary(internal=0, infrastructure=0, providers=0, consumers=0, files_read=1)


class SettingTests(TestCase):
    def setUp(self):
        self.tenant = baker.make("app.Tenant")

    def test_a_workspace_is_on_daily_at_three_with_the_reasoning_role_until_changed(self):
        setting = DependencyMapSettings.of(self.tenant)
        self.assertTrue(setting.enabled)
        self.assertEqual(setting.schedule, "0 3 * * *")
        self.assertEqual(setting.time_zone, "UTC")
        self.assertEqual(setting.model_choice.key, "role:reasoning")
        self.assertEqual(setting.next_run_at.astimezone(dt_timezone.utc).hour, 3)
        self.assertEqual(DependencyMapSettings.of(self.tenant).pk, setting.pk)

    def test_the_default_zone_is_the_first_owners(self):
        owner = baker.make("app.User", time_zone="Europe/Madrid")
        baker.make("app.Membership", user=owner, tenant=self.tenant, role="owner")
        setting = DependencyMapSettings.of(self.tenant)
        self.assertEqual(setting.time_zone, "Europe/Madrid")
        self.assertEqual(setting.next_run_at.astimezone(setting.cron_schedule.zone).hour, 3)

    def test_a_change_moves_the_next_time_and_off_clears_it(self):
        now = datetime(2026, 12, 19, 10, 0, tzinfo=dt_timezone.utc)
        setting = DependencyMapSettings.change(self.tenant, schedule="@hourly", time_zone="UTC", now=now)
        self.assertEqual(setting.next_run_at, datetime(2026, 12, 19, 11, 0, tzinfo=dt_timezone.utc))
        setting = DependencyMapSettings.change(self.tenant, enabled=False, now=now)
        self.assertIsNone(setting.next_run_at)
        setting = DependencyMapSettings.change(self.tenant, enabled=True, now=now)
        self.assertEqual(setting.next_run_at, datetime(2026, 12, 19, 11, 0, tzinfo=dt_timezone.utc))

    def test_a_bad_cron_or_a_model_from_elsewhere_saves_nothing(self):
        with self.assertRaises(InvalidSchedule):
            DependencyMapSettings.change(self.tenant, schedule="every day")
        foreign = baker.make("app.LLMProvider", available_models=["m"])
        with self.assertRaises(InvalidMapSetting):
            DependencyMapSettings.change(self.tenant, model=f"model:{foreign.pk}:m")
        own = baker.make("app.LLMProvider", tenant=self.tenant, available_models=["m"])
        with self.assertRaises(InvalidMapSetting):
            DependencyMapSettings.change(self.tenant, model=f"model:{own.pk}:unknown")
        self.assertEqual(DependencyMapSettings.of(self.tenant).schedule, "0 3 * * *")
        DependencyMapSettings.change(self.tenant, model=f"model:{own.pk}:m")
        self.assertEqual(DependencyMapSettings.of(self.tenant).model_choice.model, "m")


class ModelTests(TestCase):
    def setUp(self):
        self.tenant = baker.make("app.Tenant")
        self.provider = baker.make(
            "app.LLMProvider", tenant=self.tenant, provider_type="anthropic", display_name="Anthropic",
            api_key="k", available_models=["claude-small", "claude-large"],
        )

    def test_the_reasoning_role_by_default(self):
        self.assertIsNone(MapModel.config_for(self.tenant))
        baker.make("app.LLMRole", tenant=self.tenant, name="reasoning", provider=self.provider, model="claude-large")
        self.assertEqual(MapModel.config_for(self.tenant)["model"], "anthropic/claude-large")
        self.assertEqual(
            MapModel.label(self.tenant, DependencyMapSettings.of(self.tenant).model_choice),
            "Reasoning role (Anthropic · claude-large)",
        )

    def test_a_providers_model_picked_directly(self):
        DependencyMapSettings.change(self.tenant, model=f"model:{self.provider.pk}:claude-small")
        config = MapModel.config_for(self.tenant)
        self.assertEqual(config["model"], "anthropic/claude-small")
        self.assertEqual(config["provider_id"], str(self.provider.pk))
        keys = [o.key for o in MapModel.options(self.tenant)]
        self.assertEqual(keys[:2], ["role:reasoning", "role:code"])
        self.assertIn(f"model:{self.provider.pk}:claude-small", keys)

    def test_a_disabled_provider_is_not_configured(self):
        DependencyMapSettings.change(self.tenant, model=f"model:{self.provider.pk}:claude-small")
        self.provider.enabled = False
        self.provider.save()
        self.assertIsNone(MapModel.config_for(self.tenant))


class SchedulerTests(TestCase):
    def setUp(self):
        self.tenant = baker.make("app.Tenant")
        self.project = baker.make("app.Project", tenant=self.tenant, platform="github")
        baker.make("app.Project", tenant=self.tenant, platform="artifact")

    def test_a_due_workspace_queues_a_change_check_of_each_repository_project_once(self):
        DependencyMapSettings.of(self.tenant)
        DependencyMapSetting.objects.filter(tenant=self.tenant).update(
            next_run_at=timezone.now() - timedelta(days=3)
        )
        with mock.patch(QUEUE, return_value=True) as enqueue:
            self.assertEqual(DependencyMapScheduler().run_due(), 1)
            self.assertEqual(DependencyMapScheduler().run_due(), 0)
        enqueue.assert_called_once_with(self.project.pk, only_if_changed=True)
        setting = DependencyMapSettings.of(self.tenant)
        self.assertGreater(setting.next_run_at, timezone.now())
        self.assertIsNotNone(setting.last_run_at)

    def test_a_workspace_without_a_setting_gets_one_and_is_not_due_yet(self):
        with mock.patch(QUEUE) as enqueue:
            DependencyMapScheduler().run_due()
        enqueue.assert_not_called()
        self.assertTrue(DependencyMapSetting.objects.filter(tenant=self.tenant).exists())

    def test_an_off_workspace_is_never_due(self):
        DependencyMapSettings.change(self.tenant, enabled=False)
        DependencyMapSetting.objects.filter(tenant=self.tenant).update(next_run_at=timezone.now())
        with mock.patch(QUEUE) as enqueue:
            DependencyMapScheduler().run_due()
        enqueue.assert_not_called()


class GuessNowTests(TestCase):
    def setUp(self):
        self.tenant = baker.make("app.Tenant")
        self.project = baker.make("app.Project", tenant=self.tenant, platform="github")

    def test_guess_now_forces_every_repository_project(self):
        with mock.patch(QUEUE) as enqueue:
            self.assertEqual(DependencyMapGuessing.guess_now(self.tenant), 1)
        enqueue.assert_called_once_with(self.project.pk)

    def test_guess_now_is_refused_while_off(self):
        DependencyMapSettings.change(self.tenant, enabled=False)
        with mock.patch(QUEUE) as enqueue, self.assertRaises(MapGuessingOff):
            DependencyMapGuessing.guess_now(self.tenant)
        enqueue.assert_not_called()


class GuessJobTests(TestCase):
    def setUp(self):
        self.tenant = baker.make("app.Tenant")
        conn = baker.make("app.PlatformConnection", tenant=self.tenant, platform="github")
        self.project = baker.make(
            "app.Project", tenant=self.tenant, platform_connection=conn, deps_status=Project.DepsStatus.OK,
            deps_commit_sha=A, deps_model="claude-large", deps_analyzed_at=timezone.now(),
        )

    def _run(self, head, only_if_changed=True):
        with head_commit_patch({"sha": head} if head else None), mock.patch(INFER, return_value=_summary()) as infer:
            tasks.infer_project_dependencies.func(project_id=str(self.project.pk), only_if_changed=only_if_changed)
        return infer

    def test_an_unchanged_project_costs_nothing(self):
        self._run(A).assert_not_called()

    def test_a_moved_branch_is_guessed_at_its_new_commit(self):
        self._run(B).assert_called_once_with(mock.ANY, commit=B)

    def test_guess_now_guesses_the_unchanged(self):
        self._run(A, only_if_changed=False).assert_called_once_with(mock.ANY, commit=A)

    def test_a_scheduled_check_after_guessing_was_turned_off_does_nothing(self):
        DependencyMapSettings.change(self.tenant, enabled=False)
        self._run(B).assert_not_called()

    def test_a_guess_records_the_commit_and_the_model(self):
        from app.application import dependency_agent

        inference = mock.Mock(model_name="claude-small", provider_id=None, usage={})
        snapshot = mock.Mock()
        with mock.patch.object(dependency_agent, "RefreshProjectTopology") as use_case:
            use_case.return_value.run.return_value = _summary()
            dependency_agent.infer_and_store(self.project, inference=inference, snapshot=snapshot, commit=B)
        self.project.refresh_from_db()
        self.assertEqual((self.project.deps_commit_sha, self.project.deps_model), (B, "claude-small"))


class StatusTests(TestCase):
    def test_projects_newest_guess_first_artifacts_left_out(self):
        tenant = baker.make("app.Tenant")
        now = timezone.now()
        baker.make("app.Project", tenant=tenant, name="old", platform="github", deps_analyzed_at=now - timedelta(days=2))
        baker.make("app.Project", tenant=tenant, name="new", platform="github", deps_analyzed_at=now,
                   deps_commit_sha=B, deps_model="m")
        baker.make("app.Project", tenant=tenant, name="never", platform="github")
        baker.make("app.Project", tenant=tenant, name="build", platform="artifact")
        status = DependencyMapStatus.of(tenant)
        self.assertEqual([g.project for g in status.projects], ["new", "old", "never"])
        self.assertEqual((status.latest.project, status.latest.commit, status.latest.model), ("new", B, "m"))
