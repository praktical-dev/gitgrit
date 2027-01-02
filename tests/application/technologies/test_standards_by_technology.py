"""A standard runs only on a project that uses its technologies, and starts
by itself when a change brings one in. The job runs inline, the sandbox and
the project's files are mocks."""
from unittest import mock

from django.test import TestCase
from model_bakery import baker

from app.application.standard_runs import enqueue_for_event, enqueue_manual_run
from app.domain.events import DomainEvent
from app.domain.evidence import PathScope
from app.domain.models import CommitCheck, CommitScore, StandardExecution
from tests.support import NoPlatformLookupsMixin, queued_standards_run_inline

Status = StandardExecution.Status
DEPLOYMENT = "apiVersion: apps/v1\nkind: Deployment\n"


class Files:
    def __init__(self, files):
        self._files = files

    def files(self):
        return list(self._files)

    def read(self, path):
        return self._files.get(path)


class StandardsByTechnologyTests(NoPlatformLookupsMixin, TestCase):
    def setUp(self):
        super().setUp()
        runner = mock.patch("app.application.standard_engine.SandboxRunner")
        self.runner = runner.start().return_value
        self.addCleanup(runner.stop)
        self.runner.run.side_effect = lambda code, config: {"passed": True, "score": 100, "message": "ok", "details": {}}
        self.files = {"README.md": ""}
        files = mock.patch(
            "app.application.standard_engine.StandardEngine.files_at",
            side_effect=lambda project, revision: dict.fromkeys(PathScope, Files(self.files)) if self.files is not None else None,
        )
        self.looked = files.start()
        self.addCleanup(files.stop)
        inline = queued_standards_run_inline()
        inline.__enter__()
        self.addCleanup(inline.__exit__, None, None, None)

        tenant = baker.make("app.Tenant")
        connection = baker.make("app.PlatformConnection", tenant=tenant, platform="github", access_token="tok")
        self.project = baker.make(
            "app.Project", tenant=tenant, platform="github", platform_connection=connection, external_id="42",
            full_path="acme/repo", default_branch="main", languages=[], detected_technologies=None,
        )
        self.kubernetes = self.standard("Limits set", ["Kubernetes"])

    def standard(self, name, technologies=(), **more):
        standard = baker.make(
            "app.Standard", tenant=self.project.tenant, name=name, enabled=True, draft=False,
            criteria={"events": ["push"], "technologies": list(technologies)}, **more,
        )
        self.project.standards.add(standard)
        return standard

    def push(self, sha, branch="main", date="2027-01-02T10:00:00+00:00"):
        enqueue_for_event(DomainEvent(
            event_type="push", platform="github", external_project_id="42", ref=f"refs/heads/{branch}",
            actor="alice", raw_payload={}, commit_sha=sha, committed_at=date,
        ))
        self.project.refresh_from_db()

    def results(self, sha):
        return {e.standard.name: e.status for e in StandardExecution.objects.filter(commit_check__commit_sha=sha)}

    def uses(self, *names):
        self.project.detected_technologies = {"found": dict.fromkeys(names, "x"), "manifests_seen": ""}
        self.project.save()

    def test_the_first_run_looks_before_any_sandbox_starts(self):
        self.push("a" * 40)
        self.assertEqual(self.results("a" * 40), {"Limits set": Status.SKIPPED})
        self.assertEqual(StandardExecution.objects.get().message, "This project doesn't use Kubernetes.")
        self.runner.run.assert_not_called()
        self.assertEqual(self.project.detected_technologies["found"], {})

    def test_from_then_on_it_is_not_even_queued(self):
        self.standard("Has a README")
        self.push("a" * 40)
        self.push("b" * 40, date="2027-01-02T11:00:00+00:00")
        self.assertEqual(self.results("b" * 40), {"Has a README": Status.PASSED})
        self.assertEqual(CommitScore.objects.get(commit_sha="b" * 40).value, 100)

    def test_the_push_that_adds_the_technology_runs_it(self):
        self.standard("Has a README")
        self.uses()
        self.files = {"k8s/web.yaml": DEPLOYMENT}
        self.push("c" * 40)
        self.assertEqual(self.results("c" * 40), {"Has a README": Status.PASSED, "Limits set": Status.PASSED})
        self.assertEqual(list(self.project.detected_technologies["found"]), ["Kubernetes"])

    def test_also_when_no_other_standard_runs(self):
        self.uses()
        self.files = {"k8s/web.yaml": DEPLOYMENT}
        self.push("c" * 40)
        self.assertEqual(self.results("c" * 40), {"Limits set": Status.PASSED})

    def test_a_push_without_it_leaves_no_check_behind(self):
        self.uses()
        self.push("c" * 40)
        self.assertFalse(CommitCheck.objects.exists())
        self.runner.run.assert_not_called()

    def test_the_push_that_removes_it_stops_it(self):
        self.uses("Kubernetes")
        self.push("d" * 40)
        self.assertEqual(self.results("d" * 40), {"Limits set": Status.SKIPPED})
        self.assertEqual(self.project.detected_technologies["found"], {})

    def test_another_branch_is_judged_by_its_own_files_and_changes_nothing_for_the_project(self):
        self.uses()
        self.files = {"k8s/web.yaml": DEPLOYMENT}
        self.push("e" * 40, branch="feature/k8s")
        self.assertEqual(self.results("e" * 40), {"Limits set": Status.PASSED})
        self.assertEqual(self.project.detected_technologies["found"], {})

    def test_an_old_commit_says_nothing_about_the_project(self):
        self.uses("Kubernetes")
        self.files = {"k8s/web.yaml": DEPLOYMENT}
        self.push("f" * 40, date="2027-01-02T12:00:00+00:00")
        self.files = {"README.md": ""}
        self.push("1" * 40, date="2026-01-02T12:00:00+00:00")
        self.assertEqual(list(self.project.detected_technologies["found"]), ["Kubernetes"])

    def test_files_that_cannot_be_listed_leave_it_to_run(self):
        self.files = None
        self.push("a" * 40)
        self.assertEqual(self.results("a" * 40), {"Limits set": Status.PASSED})
        self.assertIsNone(self.project.detected_technologies)

    def test_a_project_whose_standards_ask_for_none_is_not_looked_at(self):
        self.project.standards.clear()
        self.standard("Has a README")
        self.push("a" * 40)
        self.looked.assert_not_called()

    def test_run_all_leaves_it_out_too(self):
        self.standard("Has a README")
        self.uses()
        enqueue_manual_run(self.project, self.project.standards.all())
        self.assertEqual([e.standard.name for e in StandardExecution.objects.all()], ["Has a README"])

    def test_a_standard_that_finds_nothing_to_check_says_so(self):
        self.uses("Kubernetes")
        self.files = {"k8s/web.yaml": DEPLOYMENT}
        self.runner.run.side_effect = lambda code, config: {"applicable": False, "message": "Nothing to check: no CronJobs"}
        self.push("a" * 40)
        run = StandardExecution.objects.get()
        self.assertEqual((run.status, run.message), (Status.SKIPPED, "Nothing to check: no CronJobs"))
        score = CommitScore.objects.get()
        self.assertEqual((score.value, score.failed, score.reason), (None, False, "none of its standards applies here"))
