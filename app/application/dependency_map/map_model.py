from __future__ import annotations

from app.application.dependency_map.map_model_option import MapModelOption
from app.domain.dependency_map import MapModelChoice


class MapModel:
    """The model a workspace's guesses use (rule 4), resolved against its LLM
    providers and roles."""

    @staticmethod
    def config_for(tenant) -> dict | None:
        """The picked model as the LLM client takes it (``{model, api_key,
        base_url, provider_id, model_name}``), or None when it is not
        configured (the role is unset, the provider gone or off)."""
        from app.application.standard_engine import resolve_llm_roles
        from app.application.dependency_map.dependency_map_settings import DependencyMapSettings
        from app.domain.models import LLMProvider

        choice = DependencyMapSettings.of(tenant).model_choice
        if choice.is_role:
            return resolve_llm_roles(tenant).get(choice.role)
        provider = LLMProvider.objects.filter(pk=choice.provider_id, tenant=tenant, enabled=True).first()
        if provider is None:
            return None
        return {
            "model": f"{provider.provider_type}/{choice.model}",
            "base_url": provider.base_url,
            "api_key": provider.api_key,
            "provider_id": str(provider.pk),
            "model_name": choice.model,
        }

    @staticmethod
    def label(tenant, choice: MapModelChoice) -> str:
        """The choice in words: "Reasoning role (Anthropic · model)", or
        "Provider · model"; says when it is not set up."""
        from app.domain.models import LLMProvider, LLMRole

        if choice.is_role:
            role = LLMRole.objects.filter(tenant=tenant, name=choice.role).select_related("provider").first()
            name = f"{choice.role.capitalize()} role"
            if role is None:
                return f"{name} (not set up)"
            return f"{name} ({role.provider.display_name} · {role.model})"
        provider = LLMProvider.objects.filter(pk=choice.provider_id, tenant=tenant).first()
        if provider is None:
            return f"{choice.model} (its provider is gone)"
        return f"{provider.display_name} · {choice.model}"

    @staticmethod
    def options(tenant) -> list[MapModelOption]:
        """What an admin may pick: each role, then every enabled provider's
        known models."""
        from app.domain.dependency_map.map_model_choice import ROLES
        from app.domain.models import LLMProvider

        out = [
            MapModelOption(MapModelChoice(role=role).key, MapModel.label(tenant, MapModelChoice(role=role)), "Roles")
            for role in ROLES
        ]
        for provider in LLMProvider.objects.filter(tenant=tenant, enabled=True).order_by("created_at"):
            for model in provider.available_models or []:
                choice = MapModelChoice(provider_id=str(provider.pk), model=str(model))
                out.append(MapModelOption(choice.key, f"{provider.display_name} · {model}", provider.display_name))
        return out
