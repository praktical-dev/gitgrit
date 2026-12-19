"""Entry point for dependency inference: wires the production adapters into
the ``RefreshProjectTopology`` use case.

Kept as the one name the task, the management command and the subscribers
call (``infer_and_store``), so the composition root is the only place that
knows which snapshot and which inference are in use. Pass ``inference`` /
``snapshot`` to run against a fixture or a local checkout instead.
"""
from __future__ import annotations

from app.application.ai_usage import BudgetWatch, UsageRecorder
from app.application.architecture.ports import RepositorySnapshot, TopologyInference
from app.domain.ai_usage import TokenCount, UsageCategory
from app.application.architecture.refresh import InferenceSummary, RefreshProjectTopology
from app.application.standard_engine import resolve_llm_roles
from app.domain.models import Project
from app.application.dependency_map import (
    DependencyMapGuessing,
    DependencyMapQueue,
    DependencyMapSettings,
    MapModel,
)
from app.infrastructure.topology.llm_inference import LLMTopologyInference
from app.infrastructure.topology.snapshots import snapshot_for_project


class DependencyInferenceUnavailable(RuntimeError):
    """The workspace cannot run dependency inference, and trying again will not
    change that: no reasoning model is configured, or that model's AI budget
    is missing or used up.

    The worker records this on the project and finishes the job successfully.
    """


def llm_inference_for(tenant) -> LLMTopologyInference:
    """The model the workspace picked for its dependency map
    (``MapModel``; the reasoning role by default) as a ``TopologyInference``."""
    cfg = MapModel.config_for(tenant)
    if not cfg:
        label = MapModel.label(tenant, DependencyMapSettings.of(tenant).model_choice)
        raise DependencyInferenceUnavailable(
            f"The dependency map's model, {label}, is not configured for this workspace — set it "
            "under Workspace Settings → LLM Providers, or pick another under Dependency map."
        )
    return LLMTopologyInference(cfg)


def refresh_workspace_map(tenant) -> int:
    """Guess every project in the workspace again now, from its default
    branch ("Guess now"). Raises ``MapGuessingOff`` when guessing is off.
    Returns how many projects were queued."""
    return DependencyMapGuessing.guess_now(tenant)


def refresh_stack_map(stack) -> int:
    """Guess every project in the stack again now. Raises ``MapGuessingOff``
    when guessing is off. Returns how many projects were queued."""
    return DependencyMapGuessing.guess_now(stack.tenant, stack.projects.all())


def refresh_projects_map(projects) -> int:
    """Queue a forced guess of each project, whatever the workspace setting
    (operator tooling: ``refresh_project_deps``). Returns how many."""
    project_ids = list(projects.values_list("pk", flat=True))
    for project_id in project_ids:
        DependencyMapQueue.enqueue(project_id)
    return len(project_ids)


def infer_and_store(
    project: Project,
    *,
    inference: TopologyInference | None = None,
    snapshot: RepositorySnapshot | None = None,
    commit: str = "",
) -> InferenceSummary:
    """Analyze one project and replace its edges (and, for a whole-repository
    project, the projects suggested from inside its repository).

    Reads ``commit`` when given (else the default branch) and, on success,
    records it and the model that guessed (``deps_commit_sha``,
    ``deps_model``). Sets the project's deps_status to OK on success; raises on failure (the
    caller/task records the failure and the previous map is kept). A missing
    reasoning role, or an AI budget that is missing or used up, raises
    ``DependencyInferenceUnavailable``.
    """
    inference = inference or llm_inference_for(project.tenant)
    # The workspace's own model (its provider is known) is billed and gated by
    # its budgets; an inference given explicitly (fixtures, local tooling) is not.
    billed = isinstance(inference, LLMTopologyInference) and bool(inference.provider_id)
    if billed:
        refused = BudgetWatch.refusal(project.tenant, inference.provider_id, inference.model_name)
        if refused:
            raise DependencyInferenceUnavailable(refused)
    use_case = RefreshProjectTopology(
        inference=inference,
        snapshot_factory=(
            (lambda p: snapshot) if snapshot is not None else (lambda p: snapshot_for_project(p, ref=commit))
        ),
    )
    try:
        summary = use_case.run(project)
        Project.objects.filter(pk=project.pk).update(
            deps_commit_sha=commit, deps_model=getattr(inference, "model_name", "") or ""
        )
        return summary
    finally:
        if billed:
            usage = inference.usage or {}
            UsageRecorder.record(
                tenant=project.tenant,
                provider_id=inference.provider_id,
                model=inference.model_name,
                category=UsageCategory.MAP,
                tokens=TokenCount(usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0), usage.get("calls", 0)),
                project=project,
            )
