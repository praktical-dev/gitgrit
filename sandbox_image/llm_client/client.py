from __future__ import annotations

import time
from collections.abc import Callable

from .http_transport import HttpTransport
from .provider_error import ProviderError
from .providers import PROVIDERS
from .reply import Reply

# Non-streaming, so nothing arrives until the whole reply is written.
DEFAULT_TIMEOUT = 600.0
DEFAULT_RETRIES = 3
MAX_WAIT = 65.0  # seconds; Gemini's free tier asks for up to about 60


class LLMClient:
    """Calls one model of one provider.

    ``model`` is ``<provider>/<model>``, for example ``anthropic/claude-opus-5-6``.
    The conversation is a list of messages:

    - ``{"role": "system" | "user", "content": str}``
    - ``reply.as_message()``, a model's earlier turn
    - ``{"role": "tool", "tool_call_id": str, "name": str, "content": str}``

    ``tools`` are OpenAI-style function schemas.
    """

    def __init__(self, model: str, *, api_key: str | None = None, base_url: str | None = None):
        name, _, self._model = model.partition("/")
        provider = PROVIDERS.get(name)
        if provider is None or not self._model:
            raise ValueError(f"unknown model {model!r}: expected <provider>/<model>")
        self._format = provider.wire_format(provider, base_url)
        self._headers = self._format.headers(api_key or "")
        self._http = HttpTransport(name, secret=api_key or "")

    def complete(
        self,
        messages: list[dict],
        *,
        tools: list[dict] | None = None,
        allow_tools: bool = True,
        max_tokens: int | None = None,
        insist: bool = True,
        timeout: float = DEFAULT_TIMEOUT,
        retries: int = DEFAULT_RETRIES,
        on_retry: Callable[[str], None] | None = None,
    ) -> Reply:
        """The model's next turn.

        ``allow_tools=False`` keeps ``tools`` in the request but asks the model
        not to call one (a history with tool calls needs its tools). On Claude
        that loses the cached conversation, so ``insist=False`` leaves it to
        the messages to say so there.

        Providers that cache only what they are told to (Claude) are told to
        cache the conversation: the next turn of a loop sends it again.

        Rate limits and outages are retried; ``on_retry`` hears about each.
        """
        url = self._format.completion_url(self._model)
        loses_cache = not allow_tools and self._format.forbidding_tools_loses_cache(self._model)
        if loses_cache and not insist:
            allow_tools, loses_cache = True, False
        body = self._format.request(self._model, messages, tools or [], allow_tools, max_tokens)
        if not loses_cache:
            self._format.mark_for_cache(self._model, body)
        attempt = 0
        while True:
            try:
                return self._format.reply(self._http.post(url, self._headers, body, timeout=timeout))
            except ProviderError as exc:
                attempt += 1
                if attempt > retries or not (exc.is_rate_limit or exc.is_outage):
                    raise
                wait = self._wait(exc, attempt)
                if on_retry is not None:
                    on_retry(f"{exc}; retrying in {wait:.0f}s (attempt {attempt}/{retries})")
                time.sleep(wait)

    @staticmethod
    def _wait(exc: ProviderError, attempt: int) -> float:
        """Seconds to wait: what the provider asked for, else longer each time."""
        if exc.retry_after is not None:
            return min(exc.retry_after + 1, MAX_WAIT)
        return min((20 if exc.is_rate_limit else 2) * attempt, MAX_WAIT)
