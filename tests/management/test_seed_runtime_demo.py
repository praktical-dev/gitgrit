"""seed_runtime_demo writes made-up history: it refuses to run without DEBUG,
and with it leaves the dashboards something to show."""
from datetime import timedelta
from io import StringIO

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from app.domain.models import (
    DeliverySettings,
    DependencyMapSetting,
    HostSample,
    Project,
    StandardExecution,
    Tenant,
    Worker,
)


class SeedRuntimeDemoTests(TestCase):
    @override_settings(DEBUG=False)
    def test_refuses_without_debug(self):
        with self.assertRaises(CommandError):
            call_command("seed_runtime_demo")
        assert not Tenant.objects.filter(slug__startswith="runtime-demo-").exists()

    @override_settings(DEBUG=True)
    def test_seeds_then_clears(self):
        call_command("seed_runtime_demo", stdout=StringIO())
        assert StandardExecution.objects.filter(started_at__isnull=True).exists()  # "not recorded"
        assert StandardExecution.objects.filter(uses_llm=True).exists()
        assert HostSample.objects.filter(cpu_steal_pct__gte=50).exists()
        assert HostSample.objects.values("config__concurrency").distinct().count() == 2  # a settings change
        assert set(Worker.objects.values_list("hostname", flat=True)) == {"demo-worker-a", "demo-worker-b"}
        assert HostSample.objects.values("machine").distinct().count() == 2
        assert StandardExecution.objects.exclude(worker_id=None).values("worker_id").distinct().count() == 3
        # A core and a background worker per machine, their slots recorded.
        assert Worker.objects.filter(settings__queues=["graph"]).count() == 2
        assert HostSample.objects.filter(jobs__contains=[{"task": "sync_delivery"}]).exists()
        assert HostSample.objects.filter(jobs__contains=[{"task": "infer_project_dependencies"}]).exists()
        # Dependency-map settings, and delivery syncs with one possibly stale.
        settings = {s.tenant.name: (s.enabled, s.schedule) for s in DependencyMapSetting.objects.all()}
        assert settings["Northwind Labs"] == (True, "0 3 * * *")
        assert settings["Tidewater Health"][0] is False
        assert Project.objects.exclude(deps_commit_sha="").count() == Project.objects.count()
        stale = timezone.now() - timedelta(hours=2)
        assert DeliverySettings.objects.filter(refreshed_at__lt=stale).count() == 1

        call_command("seed_runtime_demo", "--clear", stdout=StringIO())
        assert not HostSample.objects.filter(host__startswith="demo-worker-").exists()
        assert not Worker.objects.exists()
        assert not Tenant.objects.filter(slug__startswith="runtime-demo-").exists()
