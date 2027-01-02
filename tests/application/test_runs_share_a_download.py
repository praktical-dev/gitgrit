"""Many runs of one commit read one download of it, which goes when they end."""
from pathlib import Path
from unittest import mock

from django.test import TestCase
from model_bakery import baker

from app import tasks
from app.domain.models import StandardExecution
from app.infrastructure.commit_files import CommitDownload, DownloadedCommit
from tests.support import NoPlatformLookupsMixin, TmpPathMixin

SHA = "a" * 40
CODE = "def evaluate(project):\n    return {}\n"


class RunsShareADownloadTests(TmpPathMixin, NoPlatformLookupsMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.project = baker.make("app.Project", platform="github", full_path="acme/shop")
        self.check = baker.make(
            "app.CommitCheck", project=self.project, branch=self.project.default_branch, commit_sha=SHA
        )
        self.mounted = []
        self.runner = mock.Mock()
        self.runner.run.side_effect = self.sandbox

    def sandbox(self, code, config, **mounts):
        directory = mounts.get("repository_dir")
        self.mounted.append(directory and (directory, Path(directory, "files.json").is_file()))
        return {"passed": True, "score": 100, "message": "OK", "details": {}}

    def downloaded(self, *_args):
        directory = self.tmp_path / "download"
        directory.mkdir()
        commit = DownloadedCommit(directory)
        commit.write_listing(["README.md"])
        return commit

    def run_checks(self, count, fetch):
        runs = [
            baker.make(
                "app.StandardExecution", project=self.project, commit_check=self.check, event_type="push",
                standard=baker.make("app.Standard", tenant=self.project.tenant, code=CODE),
                status=StandardExecution.Status.RUNNING,
            )
            for _ in range(count)
        ]
        with mock.patch("app.application.standard_engine.SandboxRunner", return_value=self.runner), mock.patch(
            "app.application.standard_engine.StandardEngine.build_input_config", return_value={}
        ), mock.patch("app.application.standard_engine.get_platform_client"), mock.patch.object(
            CommitDownload, "fetch", side_effect=fetch
        ) as fetched:
            tasks.run_standards.func(project_id=str(self.project.pk), execution_ids=[str(r.pk) for r in runs])
        self.assertEqual(self.check.executions.filter(status="passed").count(), count)
        return fetched

    def test_one_download_for_all_of_them(self):
        fetched = self.run_checks(6, self.downloaded)
        fetched.assert_called_once()
        self.assertEqual(fetched.call_args.args[1:], ("acme/shop", SHA))
        directory = self.tmp_path / "download"
        self.assertEqual(self.mounted, [(str(directory), True)] * 6)
        self.assertFalse(directory.exists())

    def test_a_few_runs_read_what_they_need_instead(self):
        self.run_checks(4, self.downloaded).assert_not_called()
        self.assertEqual(self.mounted, [None] * 4)

    def test_without_a_download_they_read_through_the_platform(self):
        self.run_checks(5, lambda *_: None).assert_called_once()
        self.assertEqual(self.mounted, [None] * 5)
