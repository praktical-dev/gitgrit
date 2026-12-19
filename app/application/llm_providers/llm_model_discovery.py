"""Finding the models a provider's key can use, as a background job.

Discovery probes each model with one tiny completion through the LLM
client (litellm), which only the background worker loads: the web process
asks for it and shows "Finding models…" until the job is done. A provider
whose discovery is under way is ``FINDING``; the job sets it ``READY``
whatever happens, so the page never waits forever on a failed job.
"""
from __future__ import annotations

import logging

from django.db import transaction
from django.utils import timezone

from app.domain.models import LLMProvider

logger = logging.getLogger(__name__)


class LLMModelDiscovery:
    @staticmethod
    def request(provider: LLMProvider) -> None:
        """Mark the provider as finding its models and queue the job; a job
        already waiting for it is enough."""
        from procrastinate.exceptions import AlreadyEnqueued

        from app.tasks import find_llm_models

        provider.models_status = LLMProvider.ModelsStatus.FINDING
        provider.save(update_fields=["models_status"])
        try:
            # A savepoint: the unique-lock refusal must not spoil the caller's transaction.
            with transaction.atomic():
                find_llm_models.configure(queueing_lock=f"llm-models:{provider.pk}").defer(
                    provider_id=str(provider.pk))
        except AlreadyEnqueued:
            pass

    @staticmethod
    def run(provider_id: str) -> None:
        """Find the models (on the background worker). Keeps the list when
        none are found, and notes why."""
        from app.infrastructure.llm_models import discover

        provider = LLMProvider.objects.filter(pk=provider_id).first()
        if provider is None:
            return
        note = ""
        try:
            found = discover(provider.provider_type, provider.base_url, provider.api_key)
            if found.models:
                provider.available_models = found.models
            else:
                note = found.reason or "No model this key can use was found."
        except Exception as exc:  # noqa: BLE001 — the page must not wait forever
            logger.exception("finding the models of provider %s failed", provider_id)
            note = f"Could not look: {exc}"[:300]
        provider.models_status = LLMProvider.ModelsStatus.READY
        provider.models_note = note[:300]
        provider.models_checked_at = timezone.now()
        provider.save(update_fields=["available_models", "models_status", "models_note", "models_checked_at"])
