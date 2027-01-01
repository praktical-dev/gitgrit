"""A run's evidence, verified by GitGrit after the sandbox is done: against
an artifact commit's files on disk, or a Git platform at the run's commit.

The sandbox runner is mocked and returns what a standard (or a model) would
have recorded; the verifier is real."""
from unittest import mock

import requests
from django.test import TestCase
from model_bakery import baker

from app import tasks
from app.application import artifact_service
from app.application.evidence import EvidenceCollector, EvidenceSources
from app.domain.evidence import PathScope, RootedSource
from app.domain.models import ArtifactCommit, Evidence, FileListing, StandardExecution
from app.infrastructure.evidence import PlatformSource
from tests.infrastructure.test_archives import make_zip
from tests.support import defer_patch

BUILD = make_zip({"app/Dockerfile": b"FROM node:latest\nRUN npm ci\n", "app/README.md": b"# shop\n"})


def quote(text, line, supports="fail"):
    return {"kind": "quote", "path": "Dockerfile", "quote": text, "start_line": line,
            "supports": supports, "claim": "Base image"}


class ArtifactEvidenceTests(TestCase):
    def setUp(self):
        self.tenant = baker.make("app.Tenant")
        standard = baker.make("app.Standard", tenant=self.tenant, criteria={"events": ["push"]})
        self.project = artifact_service.create_artifact_project(
            self.tenant, name="Shop", external_id="shop", standard_ids=[str(standard.pk)]
        ).project

    def run_with(self, result):
        runner = mock.Mock()
        runner.run.return_value = result
        with defer_patch() as configure:
            artifact_service.upload_commit(self.project, BUILD)
        job = configure.return_value.defer.call_args.kwargs
        with mock.patch("app.application.standard_engine.SandboxRunner", return_value=runner):
            tasks.run_standards.func(**job)
        return StandardExecution.objects.get()

    def test_each_item_is_checked_against_the_commit_files(self):
        execution = self.run_with({
            "passed": False, "score": 0, "message": "Unpinned",
            "evidence": [
                quote("FROM node:latest", 1),
                quote("FROM node:20-alpine", 1),  # a hallucination
                {"kind": "file_absent", "path": "LICENSE*", "supports": "fail", "claim": "No license"},
                {"kind": "file_present", "path": "README.md", "supports": "pass", "claim": "Has a README"},
                {"kind": "nonsense"},
            ],
            "examined": {"listed": {"project": 2}, "read": ["Dockerfile"]},
        })

        rows = list(execution.evidence.all())
        self.assertEqual([r.state for r in rows], ["verified", "mismatch", "verified", "verified"])
        self.assertEqual(rows[1].observed, "FROM node:latest")  # what line 1 really says
        self.assertEqual(rows[0].revision, ArtifactCommit.objects.get().sha)
        self.assertEqual(len(rows[0].content_sha256), 64)
        self.assertEqual(execution.examined["listed"], {"project": 2})
        self.assertEqual(execution.examined["rejected_count"], 1)
        self.assertEqual(execution.evidence_summary.standing.value, "contested")
        self.assertNotIn("evidence", execution.details)
        # Only the absence needs the list of files it was checked against.
        self.assertEqual([bool(r.listing_id) for r in rows], [False, False, True, False])
        listing = rows[2].listing
        self.assertEqual((listing.paths, listing.total, listing.tenant), ("Dockerfile\nREADME.md", 2, self.tenant))

    def test_runs_over_the_same_files_share_one_list(self):
        absent = {"kind": "file_absent", "path": "LICENSE", "supports": "fail", "claim": "No license"}
        execution = self.run_with({"passed": False, "score": 0, "message": "x", "evidence": [absent, absent]})
        sources = {PathScope.PROJECT: mock.Mock(files=lambda: ["README.md", "Dockerfile"])}
        EvidenceCollector().record(execution, [absent], {}, sources, "another")
        self.assertEqual(FileListing.objects.count(), 1)

    def test_a_run_without_evidence_is_unsupported(self):
        execution = self.run_with({"passed": True, "score": 100, "message": "OK"})
        self.assertEqual(execution.evidence.count(), 0)
        self.assertEqual(execution.evidence_summary.standing.value, "unsupported")


class FakeClient:
    def __init__(self, files, fail=False):
        self.files, self.fail, self.calls = files, fail, []

    def get_tree(self, full_path, ref="", *, whole=False):
        self.calls.append(("tree", full_path, ref))
        if self.fail:
            raise requests.ConnectionError("down")
        return list(self.files)

    def get_file_content(self, full_path, path, ref=""):
        self.calls.append(("file", path, ref))
        if self.fail:
            raise requests.ConnectionError("down")
        return self.files.get(path)


class PlatformEvidenceTests(TestCase):
    def setUp(self):
        self.execution = baker.make(
            "app.StandardExecution",
            project=baker.make("app.Project", full_path="acme/mono", root_path="services/api"),
        )

    def record(self, client, items):
        sources = {
            PathScope.PROJECT: RootedSource(
                PlatformSource(client, "acme/mono", "abc123"), self.execution.project.location
            ),
            PathScope.REPOSITORY: PlatformSource(client, "acme/mono", "abc123"),
        }
        return EvidenceCollector().record(self.execution, items, {}, sources, "abc123")

    def test_reads_the_project_inside_its_repository_at_the_run_commit(self):
        client = FakeClient({"services/api/Dockerfile": "FROM python:3.13\n", "uv.lock": "x"})
        rows = self.record(client, [
            quote("FROM python:3.13", 1, supports="pass"),
            {"kind": "file_present", "path": "uv.lock", "scope": "repository", "supports": "pass", "claim": "c"},
        ])
        self.assertEqual([r.state for r in rows], ["verified", "verified"])
        self.assertIn(("file", "services/api/Dockerfile", "abc123"), client.calls)

    def test_an_outage_makes_evidence_unverifiable_not_false(self):
        rows = self.record(FakeClient({}, fail=True), [quote("FROM x", 1)])
        self.assertEqual(rows[0].state, "unverifiable")

    def test_a_file_the_platform_will_not_return_as_text_is_unverifiable(self):
        client = FakeClient({"services/api/Dockerfile": None})
        rows = self.record(client, [quote("FROM x", 1)])
        self.assertEqual(rows[0].state, "unverifiable")

    def test_recording_again_replaces_the_evidence(self):
        client = FakeClient({"services/api/Dockerfile": "FROM python:3.13\n"})
        self.record(client, [quote("FROM python:3.13", 1)])
        self.record(client, [])
        self.assertEqual(Evidence.objects.count(), 0)


class EvidenceSourcesTests(TestCase):
    def test_an_artifact_project_without_its_files_has_no_sources(self):
        project = baker.make("app.Project", platform="artifact")
        self.assertEqual(EvidenceSources().for_run(project, "sha", None), {})
