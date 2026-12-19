"""A workspace's standard run times over the public API: any member reads
them, raw runs first, the groups after, and unrecorded numbers stay null."""
from datetime import timedelta

from django.utils import timezone
from model_bakery import baker

from app.domain.models import StandardExecution
from tests.api.test_public_api import PublicAPITestCase, make_oauth_token


def _run(project, standard, *, ai=False, seconds=2.0, wait=3, recorded=True, ago_minutes=20):
    queued = timezone.now() - timedelta(minutes=ago_minutes)
    execution = baker.make(
        StandardExecution, project=project, standard_name=standard, status="passed", duration_ms=round(seconds * 1000),
        started_at=queued + timedelta(seconds=wait) if recorded else None, uses_llm=ai if recorded else None,
        memory_limit_mb=128 if recorded else None, peak_memory_kb=20480 if recorded else None,
        cpu_ms=500 if recorded else None,
    )
    StandardExecution.objects.filter(pk=execution.pk).update(created_at=queued)


class TestRuntimes(PublicAPITestCase):
    def setUp(self):
        super().setUp()
        self.project = baker.make("app.Project", tenant=self.tenant, name="acme/ledger")
        _run(self.project, "README Exists", seconds=2)
        _run(self.project, "Changelog Explains Changes", ai=True, seconds=30, wait=10)
        _run(self.project, "License File", recorded=False)

    def test_a_member_reads_runs_then_groups(self):
        member = baker.make("app.User")
        baker.make("app.Membership", user=member, tenant=self.tenant, role="member")
        self.auth = {"Authorization": f"Bearer {make_oauth_token(member)}"}

        body = self.get(f"{self.ws}/runtimes/").json()

        assert body["period"] == "7d"
        assert body["run_count"] == 3
        readme = next(r for r in body["runs"] if r["standard"] == "README Exists")
        assert readme["runtime_seconds"] == 2.0
        assert readme["wait_seconds"] == 3.0
        assert readme["peak_memory_mb"] == 20.0
        assert readme["cpu_seconds"] == 0.5
        assert readme["uses_llm"] is False
        assert body["by_standard"][0]["label"] == "Changelog Explains Changes"
        assert {g["label"] for g in body["by_ai"]} == {"AI", "Not AI", "Not recorded"}

    def test_unrecorded_numbers_are_null(self):
        old = next(r for r in self.get(f"{self.ws}/runtimes/").json()["runs"] if r["standard"] == "License File")
        assert old["wait_seconds"] is None
        assert old["uses_llm"] is None
        assert old["peak_memory_mb"] is None

    def test_filters(self):
        body = self.get(f"{self.ws}/runtimes/", ai="yes", period="24h").json()
        assert [r["standard"] for r in body["runs"]] == ["Changelog Explains Changes"]
        assert body["filters"] == {"ai": "yes"}
        assert body["runtime"]["median"] == 30.0
        assert body["wait_shares"]["within_target"] == 1.0  # waited 10 s, the default target
        assert body["wait_shares"]["within_quick"] == 0.0

    def test_bad_parameters_are_400(self):
        for params in ({"period": "1y"}, {"ai": "maybe"}, {"limit": "lots"}):
            assert self.get(f"{self.ws}/runtimes/", **params).status_code == 400

    def test_limit_caps_the_list_not_the_numbers(self):
        body = self.get(f"{self.ws}/runtimes/", limit=1).json()
        assert len(body["runs"]) == 1
        assert body["run_count"] == 3

    def test_another_workspace_is_404_or_403(self):
        other = baker.make("app.Tenant", name="Other")
        assert self.get(f"/api/v1/workspaces/{other.id}/runtimes/").status_code in (403, 404)
