"""A workspace's dependency-map setting over the API: read it with each
project's last guess, change it, and "Guess now"."""
from drf_spectacular.utils import extend_schema
from rest_framework import exceptions, status
from rest_framework.response import Response

from app.application.dependency_map import DependencyMapGuessing, DependencyMapSettings, DependencyMapStatus
from app.domain.dependency_map import InvalidMapSetting, MapGuessingOff, MapSchedulePreset
from app.domain.schedules import InvalidSchedule
from app.domain.workspace_permissions import Permission
from app.presentation.api import dependency_map_serializers as ds
from app.presentation.api.views import WorkspaceAPIView


def _body(tenant) -> dict:
    s = DependencyMapStatus.of(tenant)
    return {
        "enabled": s.enabled, "schedule": s.schedule, "time_zone": s.time_zone,
        "model": s.model_key, "model_label": s.model_label,
        "next_run_at": s.next_run_at, "last_run_at": s.last_run_at,
        "projects": [
            {"project_id": g.project_id, "project": g.project, "status": g.status, "guessed_at": g.guessed_at,
             "commit": g.commit, "model": g.model, "error": g.error}
            for g in s.projects
        ],
    }


class DependencyMapView(WorkspaceAPIView):
    permissions = {"PATCH": Permission.MANAGE_SETTINGS}

    @extend_schema(
        operation_id="get_dependency_map_setting",
        tags=["dependency-map"],
        summary="When the dependency map is guessed again, with which model, and each project's last guess",
        description=(
            "An LLM guesses each project's dependencies on this schedule, and only for projects whose "
            "default branch has a new commit since their last guess."
        ),
        responses={200: ds.DependencyMapSerializer},
    )
    def get(self, request, workspace_id):
        return Response(_body(self.tenant))

    @extend_schema(
        operation_id="update_dependency_map_setting",
        tags=["dependency-map"],
        summary="Turn guessing on or off, change its schedule, time zone or model (owners and admins)",
        request=ds.DependencyMapUpdateSerializer,
        responses={200: ds.DependencyMapSerializer},
    )
    def patch(self, request, workspace_id):
        data = ds.DependencyMapUpdateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = dict(data.validated_data)
        if "schedule" in values and (preset := MapSchedulePreset.named(values["schedule"])):
            values["schedule"] = preset.cron
        try:
            DependencyMapSettings.change(self.tenant, by=self.actor, **values)
        except (InvalidMapSetting, InvalidSchedule) as exc:
            raise exceptions.ValidationError({"detail": str(exc)}) from None
        return Response(_body(self.tenant))


class DependencyMapGuessNowView(WorkspaceAPIView):
    permissions = {"POST": Permission.MANAGE_SETTINGS}

    @extend_schema(
        operation_id="guess_dependency_map_now",
        tags=["dependency-map"],
        summary="Guess every project's dependencies again now, changed or not (owners and admins)",
        description="Queued: one LLM run per project. Refused while guessing is off.",
        request=None,
        responses={202: ds.GuessNowSerializer},
    )
    def post(self, request, workspace_id):
        try:
            queued = DependencyMapGuessing.guess_now(self.tenant)
        except MapGuessingOff as exc:
            raise exceptions.PermissionDenied(str(exc)) from None
        return Response({"queued": queued}, status=status.HTTP_202_ACCEPTED)
