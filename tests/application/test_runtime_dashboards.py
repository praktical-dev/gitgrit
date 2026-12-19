"""The runtime dashboards end to end: what a workspace member sees on Run
times, what only superusers see on the admin dashboard, and the pieces under
them (the host sampler, the configuration in force, sample retention and the
queue now)."""
from datetime import timedelta
from pathlib import Path
import tempfile

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from model_bakery import baker

from app.application.runtimes.host_sample_retention import HostSampleRetention
from app.application.runtimes.queue_now import QueueNow
from app.application.runtimes.workspace_runtimes import WorkspaceRuntimes
from app.domain.models import HostSample, Membership, StandardExecution, Worker
from app.domain.runtimes import RuntimePeriod
from app.infrastructure.runtimes.config_in_force import config_in_force, most_sandboxes
from app.infrastructure.runtimes.host_readings import HostReadings
from app.infrastructure.runtimes.host_sampler import HostSampler

HTMX = {"HTTP_HX_REQUEST": "true"}


def run(project, *, standard="README Exists", ago_minutes=30, wait=4, seconds=2.5, ai=False, recorded=True):
    queued = timezone.now() - timedelta(minutes=ago_minutes)
    execution = baker.make(
        StandardExecution, project=project, standard_name=standard, status="passed",
        duration_ms=round(seconds * 1000),
        started_at=queued + timedelta(seconds=wait) if recorded else None,
        uses_llm=ai if recorded else None, memory_limit_mb=(512 if ai else 128) if recorded else None,
        peak_memory_kb=20_000 if recorded else None,
    )
    StandardExecution.objects.filter(pk=execution.pk).update(created_at=queued)
    return execution


class WorkspaceRunTimesTests(TestCase):
    """The Run times section of the workspace's settings: loaded over HTMX when opened."""

    def setUp(self):
        self.tenant = baker.make("app.Tenant", name="Northwind Labs", slug="northwind-labs")
        self.member = baker.make("app.User")
        baker.make(Membership, user=self.member, tenant=self.tenant, role=Membership.Role.MEMBER)
        self.project = baker.make("app.Project", tenant=self.tenant, name="northwind/orders-api")
        self.client.force_login(self.member)

    def test_a_member_sees_the_runs_first_then_the_groups(self):
        run(self.project, standard="README Exists")
        run(self.project, standard="Changelog Explains Changes", ai=True, seconds=30)
        html = self.client.get(reverse("workspace_runtimes"), **HTMX).content.decode()
        assert html.index("README Exists") < html.index("By standard")
        assert "Changelog Explains Changes" in html
        assert "northwind/orders-api" in html

    def test_another_workspaces_runs_never_show(self):
        other = baker.make("app.Project", tenant=baker.make("app.Tenant", slug="acme"), name="acme/ledger")
        run(other, standard="Secret Standard Of Acme")
        html = self.client.get(reverse("workspace_runtimes"), **HTMX).content.decode()
        assert "Secret Standard Of Acme" not in html
        assert "acme/ledger" not in html

    def test_old_runs_say_not_recorded_rather_than_a_guess(self):
        run(self.project, recorded=False)
        html = self.client.get(reverse("workspace_runtimes") + "?period=24h", **HTMX).content.decode()
        assert "not recorded" in html.lower()

    def test_filters_swap_the_body_in_place(self):
        run(self.project, standard="README Exists")
        run(self.project, standard="Changelog Explains Changes", ai=True)
        response = self.client.get(reverse("workspace_runtimes") + "?ai=yes", **HTMX)
        html = response.content.decode()
        assert "<html" not in html
        assert 'id="runtimes-body"' in html
        assert "Changelog Explains Changes" in html

    def test_a_malformed_or_foreign_project_filter_shows_everything(self):
        run(self.project)
        for value in ("not-a-uuid", str(baker.make("app.Project").pk)):
            assert self.client.get(reverse("workspace_runtimes") + f"?project={value}", **HTMX).status_code == 200

    def test_ai_filter_and_groups(self):
        run(self.project, standard="README Exists")
        run(self.project, standard="Changelog Explains Changes", ai=True, seconds=30)
        run(self.project, standard="License File", recorded=False)
        everything = WorkspaceRuntimes.for_workspace(self.tenant, RuntimePeriod.parse("7d"))
        assert {g.label for g in everything.by_ai.groups} == {"AI", "Not AI", "Not recorded"}
        only_ai = WorkspaceRuntimes.for_workspace(self.tenant, RuntimePeriod.parse("7d"), ai="yes")
        assert [r.standard for r in only_ai.runs] == ["Changelog Explains Changes"]
        assert only_ai.runtime.median == 30

    def test_the_runs_table_fits_the_settings_column(self):
        run(self.project)
        html = self.client.get(reverse("workspace_runtimes"), **HTMX).content.decode()
        table = html.split("<table", 1)[1].split("</table>", 1)[0]
        assert "overflow-x-auto" not in html.split("<table", 1)[0].rsplit("<section", 1)[1]
        assert table.count("<th>") + table.count("<th ") == 5  # queued, run, wait, run time, peak memory

    def test_it_lives_in_settings_not_the_workspace_menu(self):
        settings_html = self.client.get(reverse("tenant_settings")).content.decode()
        assert 'href="#section-runtimes" data-settings-link' in settings_html
        assert f'hx-get="{reverse("workspace_runtimes")}" hx-trigger="intersect once"' in settings_html
        dashboard = self.client.get(reverse("dashboard")).content.decode()
        assert reverse("workspace_runtimes") not in dashboard

    def test_its_old_address_opens_the_settings_section(self):
        response = self.client.get(reverse("workspace_runtimes"))
        assert response["Location"] == reverse("tenant_settings") + "#section-runtimes"


class AdminSectionsTests(TestCase):
    def setUp(self):
        self.root = baker.make("app.User", is_superuser=True, is_staff=True)
        self.project = baker.make("app.Project", tenant=baker.make("app.Tenant", name="Acme Payments", slug="acme"),
                                  name="acme/ledger-service")

    def test_superusers_only(self):
        self.client.force_login(baker.make("app.User"))
        for name in ("admin_runtimes", "admin_host_sizing"):
            assert self.client.get(reverse(name)).status_code == 403

    def test_the_dashboard_loads_both_sections_lazily(self):
        self.client.force_login(self.root)
        html = self.client.get(reverse("admin_dashboard")).content.decode()
        assert reverse("admin_runtimes") in html
        assert reverse("admin_host_sizing") in html

    def test_run_times_show_the_longest_waits_with_where_they_were(self):
        self.client.force_login(self.root)
        run(self.project, wait=240, standard="Pull Request Describes Its Risk")
        html = self.client.get(reverse("admin_runtimes") + "?period=24h").content.decode()
        assert "Pull Request Describes Its Risk" in html
        assert "Acme Payments" in html

    def test_an_empty_queue_says_nothing_waiting(self):
        self.client.force_login(self.root)
        html = self.client.get(reverse("admin_runtimes")).content.decode()
        assert "nothing waiting" in html
        assert "not recorded ago" not in html

    def test_host_sizing_shows_the_workers_the_cluster_and_an_estimate(self):
        self.client.force_login(self.root)
        run(self.project)
        now = timezone.now()
        settings_a = {"concurrency": 2, "runs_per_job": 4, "memory_budget_mb": 1024, "queues": ["standards"],
                      "plain": {"memory_mb": 128, "cpus": 0.5, "timeout_seconds": 30},
                      "ai": {"memory_mb": 512, "cpus": 0.5, "timeout_seconds": 240}, "vcpus": 2, "host_memory_mb": 1905}
        online = Worker.objects.create(hostname="worker-a", machine="boot-a", started_at=now - timedelta(hours=2),
                                       last_seen=now - timedelta(seconds=30), settings=settings_a)
        Worker.objects.create(hostname="worker-b", machine="boot-b", started_at=now - timedelta(hours=3),
                              last_seen=now - timedelta(hours=1), settings=settings_a)
        baker.make(HostSample, taken_at=now - timedelta(minutes=5), host="worker-a", machine="boot-a", worker=online,
                   cpu_busy_pct=30, cpu_steal_pct=0, sandboxes_running=1, sandbox_memory_in_use_mb=128,
                   sandbox_memory_budget_mb=1024, most_sandboxes=8, queue_waiting=0, config=settings_a)

        html = self.client.get(reverse("admin_host_sizing") + "?period=24h").content.decode()

        assert "worker-a" in html and "worker-b" in html
        assert ">online<" in html and ">offline<" in html
        assert "Online now: 1 machine" in html
        assert "One more machine like worker-a" in html
        assert "estimate" in html
        assert "worker went offline" in html  # worker-b, marked as a change
        assert "Waits are within" in html
        assert "Delivery syncs across the hour" in html
        assert "data-delivery-sync-spread" in html

PROC_STAT_1 = "cpu  100 0 100 700 0 0 0 0 0 0\n"
PROC_STAT_2 = "cpu  160 0 140 760 0 0 0 40 0 0\n"  # 100 busy, 60 idle, 40 steal of 200
MEMINFO = "MemTotal:        2000000 kB\nMemFree:          100000 kB\nMemAvailable:     500000 kB\n"


class HostSamplerTests(TestCase):
    def setUp(self):
        self.proc = Path(tempfile.mkdtemp())
        (self.proc / "stat").write_text(PROC_STAT_1)
        (self.proc / "meminfo").write_text(MEMINFO)

    def test_a_sample_reads_cpu_with_steal_memory_queue_and_config(self):
        project = baker.make("app.Project")
        waiting = baker.make(StandardExecution, project=project, status=StandardExecution.Status.RUNNING)
        StandardExecution.objects.filter(pk=waiting.pk).update(created_at=timezone.now() - timedelta(seconds=90))
        sampler = HostSampler(2, readings=HostReadings(str(self.proc)))
        sampler._last_cpu = sampler.readings.cpu_times()
        (self.proc / "stat").write_text(PROC_STAT_2)

        sample = sampler.sample()

        assert (sample.cpu_busy_pct, sample.cpu_steal_pct) == (50.0, 20.0)
        assert (sample.memory_total_mb, sample.memory_available_mb) == (1953, 488)
        assert sample.queue_waiting == 1
        assert 85 <= sample.oldest_waiting_seconds <= 95
        assert sample.config["concurrency"] == 2

    def test_without_proc_the_readings_are_not_recorded(self):
        sample = HostSampler(1, readings=HostReadings("/nonexistent-proc")).sample()
        assert sample.cpu_busy_pct is None
        assert sample.memory_total_mb is None


@override_settings(SANDBOX={"MEMORY_LIMIT": "128m", "LLM_MEMORY_LIMIT": "512m", "CPU_LIMIT": 0.5, "TIMEOUT": 30,
                            "LLM_TIMEOUT": 240, "MEMORY_BUDGET": "1g", "RUNS_PER_JOB": 4, "RUNTIME": "runsc"})
class ConfigInForceTests(TestCase):
    def test_the_most_sandboxes_is_the_smaller_of_slots_and_budget(self):
        assert most_sandboxes(2, 4, 1024, 128) == 8
        assert most_sandboxes(4, 4, 1024, 128) == 8
        assert most_sandboxes(1, 1, 1024, 128) == 1

    def test_it_names_every_setting_that_shapes_the_queue(self):
        config = config_in_force(2)
        assert config["concurrency"] == 2
        assert config["memory_budget_mb"] == 1024
        assert config["plain"] == {"memory_mb": 128, "cpus": 0.5, "timeout_seconds": 30}
        assert config["ai"]["memory_mb"] == 512
        assert config["most_sandboxes"] == 8


@override_settings(HOST_SAMPLE_RETENTION_DAYS=30)
class RetentionTests(TestCase):
    def test_workers_last_seen_before_the_retention_go(self):
        Worker.objects.create(hostname="old", machine="m", started_at=timezone.now() - timedelta(days=40),
                              last_seen=timezone.now() - timedelta(days=31))
        kept = Worker.objects.create(hostname="new", machine="m", started_at=timezone.now(), last_seen=timezone.now())
        HostSampleRetention.prune()
        assert list(Worker.objects.values_list("pk", flat=True)) == [kept.pk]

    def test_samples_older_than_the_retention_go(self):
        old = baker.make(HostSample, taken_at=timezone.now() - timedelta(days=31), config={})
        new = baker.make(HostSample, taken_at=timezone.now() - timedelta(days=29), config={})
        assert HostSampleRetention.prune() == 1
        assert list(HostSample.objects.values_list("pk", flat=True)) == [new.pk]
        assert not HostSample.objects.filter(pk=old.pk).exists()


class WorkerRegistryTests(TestCase):
    def test_a_worker_registers_beats_and_stops_and_its_runs_carry_its_id(self):
        from app.infrastructure.runtimes.worker_registry import WorkerRegistry

        proc = Path(tempfile.mkdtemp())
        (proc / "meminfo").write_text(MEMINFO)
        (proc / "sys/kernel/random").mkdir(parents=True)
        (proc / "sys/kernel/random/boot_id").write_text("boot-1234\n")
        registry = WorkerRegistry.register(2, ["standards", "notifications"], HostReadings(str(proc)))
        try:
            worker = Worker.objects.get(pk=registry.id)
            assert worker.machine == "boot-1234"
            assert worker.settings["concurrency"] == 2
            assert worker.settings["queues"] == ["standards", "notifications"]
            assert worker.settings["host_memory_mb"] == 1953
            assert WorkerRegistry.current_id() == registry.id

            Worker.objects.filter(pk=registry.id).update(last_seen=timezone.now() - timedelta(minutes=5))
            registry.beat()
            assert timezone.now() - Worker.objects.get(pk=registry.id).last_seen < timedelta(seconds=5)
        finally:
            registry.stop()
        assert Worker.objects.get(pk=registry.id).stopped_at is not None
        assert WorkerRegistry.current_id() is None

    def test_the_sampler_says_which_worker_and_machine(self):
        from app.infrastructure.runtimes.worker_registry import WorkerRegistry

        proc = Path(tempfile.mkdtemp())
        (proc / "sys/kernel/random").mkdir(parents=True)
        (proc / "sys/kernel/random/boot_id").write_text("boot-9\n")
        readings = HostReadings(str(proc))
        registry = WorkerRegistry.register(1, (), readings)
        try:
            sample = HostSampler(1, readings=readings, registry=registry).sample()
        finally:
            registry.stop()
        assert sample.worker_id == registry.id
        assert sample.machine == "boot-9"


class QueueNowTests(TestCase):
    def test_which_worker_runs_what(self):
        project = baker.make("app.Project", name="acme/ledger")
        worker = Worker.objects.create(hostname="worker-a", machine="m", started_at=timezone.now(),
                                       last_seen=timezone.now())
        baker.make(StandardExecution, project=project, status=StandardExecution.Status.RUNNING,
                   standard_name="README Exists", started_at=timezone.now(), worker_id=worker.pk)
        [(name, standard, project_name, _)] = QueueNow.read().sandboxes
        assert (name, standard, project_name) == ("worker-a", "README Exists", "acme/ledger")

    def test_runs_waiting_for_a_sandbox_and_running(self):
        project = baker.make("app.Project")
        baker.make(StandardExecution, project=project, status=StandardExecution.Status.RUNNING)
        baker.make(StandardExecution, project=project, status=StandardExecution.Status.RUNNING,
                   started_at=timezone.now())
        queue = QueueNow.read()
        assert (queue.runs_waiting, queue.runs_running) == (1, 1)
        assert queue.jobs_waiting == 0


def _procrastinate_worker() -> int:
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute("INSERT INTO procrastinate_workers DEFAULT VALUES RETURNING id")
        return cursor.fetchone()[0]


def _doing_job(queue, task, worker_id, args="{}"):
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO procrastinate_jobs (queue_name, task_name, args, status, worker_id) "
            "VALUES (%s, %s, %s::jsonb, 'doing', %s) RETURNING id", [queue, task, args, worker_id])
        return cursor.fetchone()[0]


CORE_SETTINGS = {"concurrency": 2, "runs_per_job": 4, "memory_budget_mb": 1024, "queues": ["standards", "notifications"],
                 "plain": {"memory_mb": 128, "cpus": 0.5, "timeout_seconds": 30},
                 "ai": {"memory_mb": 512, "cpus": 0.5, "timeout_seconds": 240}, "vcpus": 2, "host_memory_mb": 1905}
BACKGROUND_SETTINGS = {**CORE_SETTINGS, "concurrency": 1, "queues": ["graph"]}


class CoreAndBackgroundWorkersTests(TestCase):
    """The core worker and the background worker, side by side on one
    machine: what each runs now, how its slots were spent, and no warning
    for the pair."""

    def setUp(self):
        self.root = baker.make("app.User", is_superuser=True, is_staff=True)
        self.client.force_login(self.root)
        now = timezone.now()
        self.core = Worker.objects.create(hostname="box-core", machine="boot-a", started_at=now - timedelta(hours=1),
                                          last_seen=now, settings=CORE_SETTINGS, job_worker_id=_procrastinate_worker())
        self.background = Worker.objects.create(hostname="box-background", machine="boot-a",
                                                started_at=now - timedelta(hours=1), last_seen=now,
                                                settings=BACKGROUND_SETTINGS, job_worker_id=_procrastinate_worker())

    def test_the_queue_lists_every_job_in_every_slot_with_its_worker(self):
        project = baker.make("app.Project", name="acme/ledger", tenant=baker.make("app.Tenant", name="Acme"))
        _doing_job("standards", "run_standards", self.core.job_worker_id, f'{{"project_id": "{project.pk}"}}')
        _doing_job("notifications", "deliver_notification", self.core.job_worker_id)
        _doing_job("graph", "infer_project_dependencies", self.background.job_worker_id,
                   f'{{"project_id": "{project.pk}"}}')

        rows = {(w, task, queue, about) for w, task, queue, about, _ in QueueNow.read().jobs_running}

        assert rows == {
            ("box-core", "run_standards", "standards", "acme/ledger (Acme)"),
            ("box-core", "deliver_notification", "notifications", ""),
            ("box-background", "infer_project_dependencies", "graph", "acme/ledger (Acme)"),
        }
        html = self.client.get(reverse("admin_runtimes")).content.decode()
        assert "data-jobs-running" in html and "infer_project_dependencies" in html

    def test_host_sizing_groups_workers_by_machine_and_does_not_flag_the_pair(self):
        now = timezone.now()
        for minute in range(3):
            baker.make(HostSample, taken_at=now - timedelta(minutes=minute + 1), host="box-core", machine="boot-a",
                       worker=self.core, config=CORE_SETTINGS, queue_waiting=2,
                       jobs=[{"task": "run_standards", "queue": "standards"},
                             {"task": "deliver_notification", "queue": "notifications"}])
            baker.make(HostSample, taken_at=now - timedelta(minutes=minute + 1), host="box-background",
                       machine="boot-a", worker=self.background, config=BACKGROUND_SETTINGS, queue_waiting=2,
                       jobs=[{"task": "sync_delivery", "queue": "graph"}])

        html = self.client.get(reverse("admin_host_sizing") + "?period=24h").content.decode()

        assert html.count("data-worker-machine=") == 1
        assert 'data-worker-role="core"' in html and 'data-worker-role="background"' in html
        assert "workers that run standards share" not in html
        assert "Several workers serving standards share a machine" not in html
        assert "data-slot-time" in html and "sync_delivery" in html
        assert "Standards waited while a core slot ran something else" in html


class WorkerJobsTests(TestCase):
    def test_a_worker_notes_its_job_id_and_samples_the_jobs_in_its_slots(self):
        from app.infrastructure.runtimes.worker_registry import WorkerRegistry

        proc = Path(tempfile.mkdtemp())
        readings = HostReadings(str(proc))
        registry = WorkerRegistry.register(1, ["graph"], readings)
        try:
            assert HostSampler(1, readings=readings, registry=registry).sample().jobs is None
            job_worker = _procrastinate_worker()
            registry.attach_job_worker(job_worker)
            _doing_job("graph", "sync_delivery", job_worker)
            _doing_job("graph", "snapshot_workspace_usage", _procrastinate_worker())  # another worker's
            sample = HostSampler(1, readings=readings, registry=registry).sample()
        finally:
            registry.stop()
        assert Worker.objects.get(pk=registry.id).job_worker_id == job_worker
        assert sample.jobs == [{"task": "sync_delivery", "queue": "graph"}]
