from __future__ import annotations

from dataclasses import dataclass, field

from .token_usage import TokenUsage
from .tool_call import ToolCall


@dataclass(frozen=True)
class Reply:
    """A model's turn."""

    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: TokenUsage = TokenUsage()
    # The reply stopped at the output limit.
    cut_off: bool = False
    # The turn exactly as the provider sent it. It goes back unchanged:
    # thinking blocks and signatures are only accepted that way.
    native: dict | None = None

    def as_message(self) -> dict:
        """This turn as the conversation's next message."""
        return {"role": "assistant", "content": self.text, "native": self.native}
