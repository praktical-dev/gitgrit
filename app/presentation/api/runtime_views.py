"""A workspace's standard run times over the API: the same numbers as the
Run times page, raw runs first."""
from dataclasses import asdict

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import exceptions
from rest_framework.response import Response

from app.application.runtimes.workspace_runtimes import WorkspaceRuntimes
from app.domain.runtimes import RuntimePeriod
from app.presentation.api import runtime_serializers as rs
from app.presentation.api.views import WorkspaceAPIView

MAX_RUNS = 500


def _spread(spread) -> dict:
    return asdict(spread)


def _group(group) -> dict:
    return {"label": group.label, "runs": group.runs, "runtime": _spread(group.runtime),
            "wait": _spread(group.wait), "not_recorded": group.not_recorded}


def _run(run) -> dict:
    return {
        "id": run.execution_id, "queued_at": run.queued_at, "started_at": run.started_at,
        "standard": run.standard, "project": run.project, "project_id": run.project_id, "commit": run.commit,
        "status": run.status, "uses_llm": run.uses_llm, "wait_seconds": run.wait_seconds,
        "runtime_seconds": run.runtime_seconds, "memory_limit_mb": run.memory_limit_mb,
        "peak_memory_mb": run.peak_memory_mb, "cpu_seconds": None if run.cpu_ms is None else run.cpu_ms / 1000,
    }


class WorkspaceRuntimesView(WorkspaceAPIView):
    @extend_schema(
        operation_id="get_runtimes",
        tags=["runtimes"],
        summary="How long the workspace's standards take to run, and wait in line",
        description=(
            "The period's standard runs, newest first, then their run time and wait (median, 90th "
            "percentile, longest, total) overall, by standard, by project, and AI or not. A run is AI when "
            "its standard's `evaluate` takes `llm`. Runs from before these numbers were kept have nulls: "
            "not recorded, never guessed."
        ),
        parameters=[
            OpenApiParameter("period", str, required=False, enum=rs.RUNTIME_PERIODS,
                             description="The last 24 hours, 7 days (default) or 30 days."),
            OpenApiParameter("standard", str, required=False, description="Only this standard, by name."),
            OpenApiParameter("project", str, required=False, description="Only this project, by id."),
            OpenApiParameter("ai", str, required=False, enum=rs.AI_FILTERS,
                             description="Only AI runs, only the others, or only those not recorded."),
            OpenApiParameter("limit", int, required=False,
                             description=f"Most runs to list (default 50, at most {MAX_RUNS})."),
        ],
        responses={200: rs.WorkspaceRuntimesSerializer},
    )
    def get(self, request, workspace_id):
        params = request.query_params
        period_key = params.get("period", "7d")
        if period_key not in rs.RUNTIME_PERIODS:
            raise exceptions.ValidationError({"period": "Pick 24h, 7d or 30d."})
        ai = params.get("ai", "")
        if ai and ai not in rs.AI_FILTERS:
            raise exceptions.ValidationError({"ai": "Pick yes, no or unknown."})
        try:
            limit = min(MAX_RUNS, max(1, int(params.get("limit", 50))))
        except ValueError:
            raise exceptions.ValidationError({"limit": "A whole number."}) from None
        period = RuntimePeriod.parse(period_key)
        r = WorkspaceRuntimes.for_workspace(
            self.tenant, period, standard=params.get("standard", ""), project=params.get("project", ""), ai=ai,
        )
        filters = {k: v for k, v in (("standard", r.standard), ("project", r.project), ("ai", r.ai)) if v}
        return Response({
            "period": period.key,
            "starts": period.start(r.now).isoformat(),
            "filters": filters,
            "runs": [_run(run) for run in r.runs[:limit]],
            "run_count": len(r.runs),
            "runtime": _spread(r.runtime),
            "wait": _spread(r.wait),
            "wait_shares": asdict(r.wait_shares),
            "by_standard": [_group(g) for g in r.by_standard.groups],
            "by_project": [_group(g) for g in r.by_project.groups],
            "by_ai": [_group(g) for g in r.by_ai.groups],
        })
