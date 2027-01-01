from __future__ import annotations

from django.db import IntegrityError, transaction
from django.utils import timezone

from app.domain import schedules
from app.domain.dependency_map import DEFAULT_SCHEDULE, InvalidMapSetting, MapModelChoice


class DependencyMapSettings:
    """A workspace's dependency-map setting: read with its defaults, changed
    by an admin (the caller checks who)."""

    @staticmethod
    def of(tenant):
        """The workspace's ``DependencyMapSetting``, made with the defaults
        the first time: on, daily at 03:00 in the first owner's time zone
        (UTC when they have none), the reasoning role."""
        from app.domain.models import DependencyMapSetting

        setting = DependencyMapSetting.objects.filter(tenant=tenant).first()
        if setting is not None:
            return setting
        zone = DependencyMapSettings.default_time_zone(tenant)
        setting = DependencyMapSetting(tenant=tenant, schedule=DEFAULT_SCHEDULE, time_zone=zone)
        setting.next_run_at = setting.cron_schedule.next_run(timezone.now())
        try:
            with transaction.atomic():
                setting.save()
        except IntegrityError:  # made by someone else meanwhile
            return DependencyMapSetting.objects.get(tenant=tenant)
        return setting

    @staticmethod
    def default_time_zone(tenant) -> str:
        from app.domain.models import Membership

        owner = (
            Membership.objects.filter(tenant=tenant, role=Membership.Role.OWNER)
            .exclude(user__time_zone="")
            .order_by("created_at")
            .select_related("user")
            .first()
        )
        return owner.user.time_zone if owner else "UTC"

    @staticmethod
    def change(tenant, *, by=None, enabled=None, schedule=None, time_zone=None, model=None, now=None):
        """Change what is given, keep the rest. ``schedule`` is a cron or a
        macro, read in ``time_zone``; ``model`` is a ``MapModelChoice`` key.
        Raises ``InvalidMapSetting`` (or ``schedules.InvalidSchedule``)
        without saving anything."""
        from app.domain.models import LLMProvider

        now = now or timezone.now()
        setting = DependencyMapSettings.of(tenant)
        cron = schedules.CronSchedule.parse(
            setting.schedule if schedule is None else schedule,
            setting.time_zone if time_zone is None else time_zone,
        )
        choice = setting.model_choice if model is None else MapModelChoice.of_key(model)
        if not choice.is_role:
            provider = LLMProvider.objects.filter(pk=choice.provider_id, tenant=tenant).first()
            if provider is None:
                raise InvalidMapSetting("That LLM provider is not one of this workspace's.")
            if choice.model not in (provider.available_models or []):
                raise InvalidMapSetting(f"{provider.display_name} has no model {choice.model!r}.")
        changed = setting.apply(
            enabled=setting.enabled if enabled is None else bool(enabled), schedule=cron, model=choice, now=now
        )
        if changed:
            setting.updated_by = by
            setting.save()
        return setting
