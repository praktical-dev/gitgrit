"""Prompt caching for the agentic loop.

Every round-trip of the loop re-sends the whole conversation, so most input
tokens are ones the provider has already seen. Caching them makes repeat reads
cost a tenth of the normal input price.

OpenAI and Gemini cache automatically. Claude caches only up to a marked
breakpoint, so on Claude models we ask LiteLLM to put one on the last message
of each request (on Bedrock it becomes a ``cachePoint``). The next request
in the loop then reads everything up to that point from the cache and pays the
write premium (1.25x) only on what is new.

Only ``anthropic/`` models and Claude on ``bedrock/`` get the breakpoint. On
Gemini LiteLLM turns a marked message into an explicit cached-content resource
(with storage cost and a minimum size), which implicit caching already makes
unnecessary. Vertex AI Claude is left out until it is verified there.

A copy of this file lives in ``app/infrastructure/prompt_cache.py`` for the
in-process agent: the sandbox image cannot import app code. Change both.
"""
from __future__ import annotations


class PromptCache:
    """Says whether a model gets a cache breakpoint, and reads cache hits off
    a response's usage."""

    _BREAKPOINT_ON_LAST_MESSAGE = {
        "cache_control_injection_points": [{"location": "message", "index": -1}]
    }

    def __init__(self, model: str):
        name = (model or "").lower()
        self._enabled = name.startswith("anthropic/") or (
            name.startswith("bedrock/") and "claude" in name
        )

    @property
    def enabled(self) -> bool:
        return self._enabled

    def request_kwargs(self) -> dict:
        """Extra ``litellm.completion`` arguments for a request whose prefix
        the next request will repeat. Empty for models that cache on their own.

        Leave them off a request that changes ``tools`` or ``tool_choice``:
        Anthropic drops the message cache then, so the write would be paid
        for and never read."""
        if not self._enabled:
            return {}
        return {k: [dict(p) for p in v] for k, v in self._BREAKPOINT_ON_LAST_MESSAGE.items()}

    @staticmethod
    def tokens(usage) -> tuple[int, int]:
        """``(read, written)`` cached input tokens in a LiteLLM usage object.
        Both are already counted in ``prompt_tokens``."""
        details = getattr(usage, "prompt_tokens_details", None) if usage else None
        if details is None:
            return 0, 0
        read = getattr(details, "cached_tokens", 0) or 0
        written = getattr(details, "cache_creation_tokens", 0) or 0
        return int(read), int(written)
