from __future__ import annotations

import logging
import shutil
import tempfile
import threading
import time
from collections import Counter
from pathlib import Path

from django.db.models import QuerySet
from django.utils import timezone

from app.domain.events import DomainEvent, StandardRunTimed
from app.domain.models import (
    AuthMethod,
    LLMRole,
    Project,
    Standard,
    StandardExecution,
)
from app.domain.standards import BranchFilter, FilterSubject, StandardCode, StandardResult
from app.infrastructure import archives, upload_storage
from app.infrastructure.commit_files import CommitDownload, DownloadedCommit
from app.infrastructure.platform_client import get_platform_client
from app.infrastructure.runtimes.worker_registry import WorkerRegistry
from app.infrastructure.sandbox.runner import SANDBOX_TMP, SandboxRunner
from app.application.ai_usage import BudgetWatch, UsageRecorder
from app.application.evidence import EvidenceCollector, EvidenceSources
from app.application.event_bus import publish
from app.domain.sandbox_runs import SandboxInput
from app.infrastructure.sandbox.limits_in_force import limits_in_force
from app.infrastructure.sandbox.memory_gate import SandboxMemoryGate

logger = logging.getLogger(__name__)


def resolve_llm_roles(tenant) -> dict:
    """Resolve a tenant's configured LLM roles into a flat map the sandbox can
    consume: role name -> {model, base_url, api_key}. The model string is
    ``provider_type/model``, as the LLM client takes it. Empty when nothing is set.

    Shared by the StandardEngine (real runs) and the standard editor's test run.
    """
    roles = LLMRole.objects.filter(
        tenant=tenant, provider__enabled=True
    ).select_related("provider")
    return {
        role.name: {
            "model": f"{role.provider.provider_type}/{role.model}",
            "base_url": role.provider.base_url,
            "api_key": role.provider.api_key,  # decrypted here; plaintext only in /input.json
            # Who the tokens are billed to (``ai_usage``): echoed back in the
            # run's usage, never used to call the provider.
            "provider_id": str(role.provider_id),
            "model_name": role.model,
        }
        for role in roles
    }


class StandardEngine:
    def __init__(self) -> None:
        self._runner = None
        # Artifact projects: commit SHA -> host directory holding that commit's
        # extracted files, shared by every run of the job (see close()).
        self._commit_dirs: dict[str, str] = {}
        # GitHub and GitLab projects: (project id, commit SHA) -> the commit
        # downloaded for the job (see download_commits).
        self._downloads: dict[tuple, DownloadedCommit] = {}
        self._evidence_sources = EvidenceSources()
        # A job's runs may go at once (``run_standards``): one extracts a
        # commit's files while the others wait for them.
        self._commit_dirs_lock = threading.Lock()

    @property
    def runner(self) -> SandboxRunner:
        if self._runner is None:
            self._runner = SandboxRunner()
        return self._runner

    def resolve_projects(
        self, event: DomainEvent, installation_id: int | None = None
    ) -> QuerySet[Project]:
        """Find all projects matching the webhook's platform + external ID.

        ``installation_id`` narrows the match to the GitHub App connections
        holding that installation. An App delivery is authenticated with one
        secret shared by every installation of the App, so without this narrowing
        a delivery would also fire standards in an unrelated workspace that
        happens to connect the same repository by token — a workspace that
        installation was never granted anything by.
        """
        projects = Project.objects.filter(
            platform=event.platform,
            external_id=event.external_project_id,
        ).select_related("platform_connection", "tenant")
        if installation_id is not None:
            projects = projects.filter(
                platform_connection__auth_method=AuthMethod.GITHUB_APP,
                platform_connection__installation_id=installation_id,
            )
        return projects

    def get_standards_for_project(
        self,
        project: Project,
        event_type: str,
        ref: str | None = None,
        target_ref: str | None = None,
        contents: FilterSubject | None = None,
    ) -> list[Standard]:
        """Return the project's attached, enabled, non-draft standards whose
        criteria match the event. ``target_ref`` is a pull request's target
        branch; when given, the Branch/Tag Filter matches it instead of ``ref``.
        ``contents``: see ``Project.filter_subject``."""
        subject = project.filter_subject(event_type, ref, target_ref, contents)
        return [s for s in project.standards.filter(enabled=True, draft=False) if s.filters.let_through(subject)]

    def runnable_standards(
        self, project: Project, standards: list[Standard]
    ) -> list[Standard]:
        """Filter to the standards that would run on a manual check of this
        project: enabled, non-draft, and criteria-matching (event check
        skipped, like manual runs)."""
        subject = project.filter_subject()
        return [s for s in standards if s.enabled and not s.draft and s.filters.let_through(subject)]

    def standards_for_branch(self, project: Project, branch: str) -> list[Standard]:
        """The project's current runnable standards that apply to ``branch``:
        attached, enabled, non-draft, matching its languages, and whose
        Branch/Tag Filter (if any) matches the branch. What a manual run on a
        branch or one of its commits runs."""
        subject = project.filter_subject(ref=branch)
        return [s for s in project.standards.filter(enabled=True, draft=False) if s.filters.let_through(subject)]

    def left_out_by_project(
        self, project: Project, standards, event_type: str | None = None, ref: str | None = None,
        target_ref: str | None = None, contents: FilterSubject | None = None,
    ) -> list[Standard]:
        """Of ``standards``, the active ones that would run but for not being
        for the project, by the languages and technologies it was last seen to
        have. The job looks again (``CheckContents``). No ``event_type`` for a
        run someone asked for."""
        subject = project.filter_subject(event_type, ref, target_ref, contents)
        return [
            s for s in standards if s.enabled and not s.draft and s.filters.only_miss_the_project(subject)
        ]

    @staticmethod
    def _artifact_commit(project: Project, read_at: str):
        """The artifact project's commit a run reads: the one whose SHA
        ``read_at`` is, else the latest on the branch it names."""
        commits = project.artifact_commits.order_by("-created_at")
        commit = commits.filter(sha=read_at).first() if read_at else None
        return commit or commits.filter(branch=read_at or project.default_branch).first()

    def _commit_dir(self, project: Project, read_at: str) -> str | None:
        """The host directory holding the files of the artifact project's
        commit a run reads: the commit whose SHA ``read_at`` is, else the
        latest one on the branch it names. None when there is none.
        Extracted once per job, under the directory the sandbox can mount."""
        commit = self._artifact_commit(project, read_at)
        if commit is None:
            return None
        with self._commit_dirs_lock:
            return self._extracted(commit)

    def _extracted(self, commit) -> str:
        if commit.sha not in self._commit_dirs:
            Path(SANDBOX_TMP).mkdir(parents=True, exist_ok=True)
            target = Path(tempfile.mkdtemp(prefix="commit-", dir=SANDBOX_TMP))
            target.chmod(0o755)  # the sandbox's user must be able to read it
            try:
                archives.extract(upload_storage.read_file(commit.archive_key), target)
            except Exception:
                shutil.rmtree(target, ignore_errors=True)
                raise
            self._commit_dirs[commit.sha] = str(target)
        return self._commit_dirs[commit.sha]

    def files_at(self, project: Project, revision: str) -> dict:
        """The project's and its repository's files at ``revision``, as the
        host reads them (``EvidenceSources.for_run``)."""
        commit_dir = self._commit_dir(project, revision) if project.is_artifact else None
        return self._evidence_sources.for_run(project, revision, commit_dir)

    # Below this many runs of a commit, reading the few files they need is
    # quicker than downloading all of them.
    WORTH_DOWNLOADING = 5

    def download_commits(self, project: Project, executions) -> None:
        """Download each commit that enough of these runs read, before they
        start: hundreds of standards reading file by file would use up the
        platform's hourly limit. Without one, a run reads through the API."""
        if project.is_artifact:
            return
        runs = Counter(e.commit_check.commit_sha for e in executions if e.commit_check)
        for sha, count in runs.items():
            if not sha or count < self.WORTH_DOWNLOADING:
                continue
            try:
                client = get_platform_client(project.platform_connection)
            except Exception:
                logger.warning("No platform client to download %s", project.name, exc_info=True)
                return
            if commit := CommitDownload(SANDBOX_TMP).fetch(client, project.full_path, sha):
                self._downloads[project.pk, sha] = commit

    def close(self) -> None:
        """Remove the commit files kept for this job's runs."""
        for commit in self._downloads.values():
            commit.remove()
        self._downloads.clear()
        for path in self._commit_dirs.values():
            shutil.rmtree(path, ignore_errors=True)
        self._commit_dirs.clear()

    def build_input_config(self, project: Project, ref: str | None = None) -> dict:
        """Build the /input.json payload for a project run. Attaches llm_roles
        only when the workspace has configured them, so deterministic standards
        are unaffected. ``ref`` is the branch or tag the sandbox reads the
        repository at; empty means the default branch. The background job
        builds this once per project (it fetches the access token) and
        ``run_execution`` overlays each execution's own ref."""
        input_config = {
            "platform": project.platform,
            "project_id": project.external_id,
            "full_path": project.full_path,
            # A project inside a monorepo reads its files from here.
            "root_path": project.root_path,
            "ref": BranchFilter.name_of(ref),
        }
        # An artifact project's files are mounted into the sandbox (see
        # run_execution): no platform to call, no token to call it with.
        if not project.is_artifact:
            # Route through the auth-method seam. For GitHub App connections the
            # installation token is scoped to this project's repository; PAT
            # connections return their stored token unchanged.
            input_config["access_token"] = project.platform_connection.get_access_token(
                repositories=[project.full_path]
            )
            input_config["base_url"] = project.platform_connection.base_url
        llm_roles = resolve_llm_roles(project.tenant)
        if llm_roles:
            input_config["llm_roles"] = llm_roles
        return input_config

    @staticmethod
    def _budget_refusal(project, code: str, llm_roles: dict) -> str | None:
        """Why this run may not call its models (``ai_usage.ModelAccess``):
        only a standard that asks for the ``llm`` spends tokens, and it is
        held back when any of the workspace's role models has no budget, or
        a stop-at-limit budget that is used up."""
        if not llm_roles or not StandardCode(code).uses_llm:
            return None
        for role in llm_roles.values():
            refused = BudgetWatch.refusal(project.tenant, role.get("provider_id"), role.get("model_name"))
            if refused:
                return refused
        return None

    def _timed(self, execution: StandardExecution, given: SandboxInput, run):
        """Run the sandbox once its memory limit fits in the worker's budget
        (``SandboxMemoryGate``), noting on the execution when it started (the
        end of its wait in line), its limit and how long it took, and
        announcing it (``StandardRunTimed``) — also when the run raises,
        since the sandbox time was spent all the same."""
        limit = limits_in_force().for_run(bool(given.config.get("llm_roles")))
        execution.memory_limit_mb = limit.memory_mb
        with SandboxMemoryGate.shared().hold(limit.memory_mb):
            execution.started_at = timezone.now()
            execution.worker_id = WorkerRegistry.current_id()
            started = time.monotonic()
            try:
                return run()
            finally:
                self._took(execution, started)

    @staticmethod
    def _took(execution: StandardExecution, started: float) -> None:
        execution.duration_ms = round((time.monotonic() - started) * 1000)
        publish(StandardRunTimed(
            project_id=str(execution.project_id), tenant_id=str(execution.project.tenant_id),
            trigger=execution.event_type, run_ms=execution.duration_ms,
        ))

    def _record_evidence(self, execution: StandardExecution, result: dict, read_at: str) -> None:
        """Verify the run's evidence against the files it read, outside the
        sandbox, and keep it on the run (``EvidenceCollector``). Never
        fails the run: evidence that cannot be checked is unverifiable."""
        project = execution.project
        revision = read_at or project.default_branch
        if project.is_artifact and (commit := self._artifact_commit(project, read_at)):
            revision = commit.sha  # pinned, even when the run named a branch
        raw = result.pop("evidence", None) or []
        examined = result.pop("examined", None) or {}
        try:
            commit_dir = self._commit_dir(project, read_at) if project.is_artifact and raw else None
            downloaded = self._downloads.get((project.pk, revision))
            sources = self._evidence_sources.for_run(project, revision, commit_dir, downloaded) if raw else {}
            EvidenceCollector().record(execution, raw, examined, sources, revision)
        except Exception:
            logger.exception("Recording the evidence of execution %s", execution.pk)

    def run_execution(self, execution: StandardExecution, input_config: dict) -> dict:
        """Run one already-created ``StandardExecution`` and record its result.

        The single place a standard's code meets the sandbox. The repository
        is read at the commit its ``CommitCheck`` is pinned to, so every
        standard of a check reads the same code; a run with no pinned commit
        reads ``execution.ref``: the event's branch for webhook runs, the
        branch the Branch/Tag Filter names for manual runs, or "" for the
        default branch. Fills in status, score, message and details (as
        ``StandardResult`` reads them) and logs, then returns the runner's result
        enriched with the standard/execution/project identity.
        """
        standard = execution.standard
        project = execution.project

        logger.info(
            "Running standard '%s' for project '%s' (event=%s)",
            standard.name,
            project.name,
            execution.event_type,
        )
        check = execution.commit_check
        read_at = (check.commit_sha if check else "") or BranchFilter.name_of(execution.ref)
        # The snapshot recorded when the run was queued, so a standard edited
        # in between does not run code other than the one on record.
        version = execution.standard_version
        code = version.code if version else standard.code
        # Only a standard that asks for the llm gets the AI roles, and with
        # them the model library and an AI run's limits.
        given = SandboxInput.for_standard({**input_config, "ref": read_at}, code)
        execution.uses_llm = given.uses_llm
        config = given.config
        refused = self._budget_refusal(project, code, input_config.get("llm_roles") or {})
        if refused:
            result = {"passed": False, "score": 0, "message": refused, "details": {"error": True, "ai_budget": True}}
        elif downloaded := self._downloads.get((project.pk, read_at)):
            result = self._timed(
                execution, given, lambda: self.runner.run(code, config, repository_dir=str(downloaded.directory))
            )
        elif not project.is_artifact:
            result = self._timed(execution, given, lambda: self.runner.run(code, config))
        elif project_dir := self._commit_dir(project, read_at):
            result = self._timed(execution, given, lambda: self.runner.run(code, config, project_dir=project_dir))
        else:
            branch = BranchFilter.name_of(execution.ref) or project.default_branch
            message = f"No commit of {project.name} has been uploaded to {branch} yet."
            result = {"passed": False, "score": 0, "message": message, "details": {"error": True}}

        answer = StandardResult.of(result)
        if not isinstance(result, dict):
            result = {"passed": False, "score": 0, "message": answer.message, "details": answer.details}
        execution.status = answer.status
        execution.score = answer.score
        execution.message = answer.message
        execution.details = answer.details
        execution.logs = result.get("logs", [])
        resources = result.pop("resources", None) or {}
        execution.peak_memory_kb = resources.get("peak_memory_kb")
        execution.cpu_ms = resources.get("cpu_ms")
        execution.save()
        self._record_evidence(execution, result, read_at)
        UsageRecorder.record_standard_run(
            execution, (result.get("details") or {}).get("llm_usage") or {}, input_config.get("llm_roles") or {}
        )

        result["standard_id"] = str(standard.id)
        result["standard_name"] = standard.name
        result["execution_id"] = str(execution.id)
        result["project_id"] = str(project.id)
        result["project_name"] = project.name
        return result
