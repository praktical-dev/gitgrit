from __future__ import annotations

from abc import ABC, abstractmethod

from ..provider import Provider
from ..reply import Reply

# Several providers reject a blank text block, and an empty file is a fair
# tool result.
EMPTY = "(empty)"


class WireFormat(ABC):
    """Turns a conversation into one provider's request, and its response into
    a ``Reply``."""

    def __init__(self, provider: Provider, base_url: str | None = None):
        self._provider = provider
        self._base = provider.base_url(base_url)

    @abstractmethod
    def completion_url(self, model: str) -> str: ...

    @abstractmethod
    def headers(self, api_key: str) -> dict: ...

    @abstractmethod
    def request(
        self, model: str, messages: list[dict], tools: list[dict], allow_tools: bool, max_tokens: int | None
    ) -> dict: ...

    @abstractmethod
    def reply(self, data: dict) -> Reply: ...

    def forbidding_tools_loses_cache(self, model: str) -> bool:
        return False

    def mark_for_cache(self, model: str, body: dict) -> None:
        """Ask the provider to cache ``body`` up to its end, and up to the end
        of its system prompt, which other conversations share. Nothing to do for
        most: OpenAI, Gemini and the like cache on their own."""

    def models_url(self) -> str:
        return self._base + self._provider.models_path

    def model_names(self, data: dict) -> list[str]:
        """The models in the answer from ``models_url``."""
        return [m["id"] for m in data.get("data") or [] if isinstance(m, dict) and m.get("id")]

    @staticmethod
    def _system_text(messages: list[dict]) -> str:
        return "\n\n".join(m["content"] for m in messages if m["role"] == "system")

    @staticmethod
    def _add_turn(turns: list[dict], role: str, key: str, blocks: list[dict]) -> None:
        """Append blocks, to the last turn when it has the same role: turns
        must alternate, and the results of one turn's tool calls go together."""
        if turns and turns[-1]["role"] == role:
            turns[-1] = {**turns[-1], key: [*turns[-1][key], *blocks]}
        else:
            turns.append({"role": role, key: list(blocks)})
