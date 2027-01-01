from __future__ import annotations

from ..provider import Provider
from ..reply import Reply
from .anthropic_messages import AnthropicMessages
from .gemini_generate import GeminiGenerate
from .wire_format import WireFormat


class VertexGenerate(WireFormat):
    """Google Vertex AI: Gemini's format for Gemini, Anthropic's for Claude.

    The base URL ends at the project's location
    (``…/v1/projects/<project>/locations/<location>``) and the key is a
    short-lived access token. The app makes both from the workspace's service
    account (``VertexSignIn``), so the account's private key never reaches the
    sandbox.
    """

    def __init__(self, provider: Provider, base_url: str | None = None):
        super().__init__(provider, base_url)
        self._gemini = GeminiGenerate(provider, base_url)
        self._anthropic = AnthropicMessages(provider, base_url)

    def completion_url(self, model: str) -> str:
        if self._is_claude(model):
            return f"{self._base}/publishers/anthropic/models/{model}:rawPredict"
        return f"{self._base}/publishers/google/models/{model}:generateContent"

    def headers(self, api_key: str) -> dict:
        return {"Authorization": f"Bearer {api_key}"}

    def request(self, model, messages, tools, allow_tools, max_tokens) -> dict:
        if not self._is_claude(model):
            return self._gemini.request(model, messages, tools, allow_tools, max_tokens)
        body = self._anthropic.request(model, messages, tools, allow_tools, max_tokens)
        del body["model"]  # it is in the URL
        return {"anthropic_version": "vertex-2023-10-16", **body}

    def forbidding_tools_loses_cache(self, model: str) -> bool:
        return self._is_claude(model)

    def mark_for_cache(self, model: str, body: dict) -> None:
        if self._is_claude(model):
            self._anthropic.mark_for_cache(model, body)

    def reply(self, data: dict) -> Reply:
        # Only Anthropic's answers have a stop_reason.
        return (self._anthropic if "stop_reason" in data else self._gemini).reply(data)

    @staticmethod
    def _is_claude(model: str) -> bool:
        return model.startswith("claude")
