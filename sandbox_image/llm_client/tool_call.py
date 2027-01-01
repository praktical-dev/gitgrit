from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ToolCall:
    """One tool the model asked to run."""

    id: str
    name: str
    arguments: dict = field(default_factory=dict)
