from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TokenUsage:
    """What one call spent. ``input`` counts cached tokens too, and ``output``
    counts the model's thinking: providers report these differently, and each
    wire format adds them up."""

    input: int = 0
    output: int = 0
    # Parts of ``input``, kept apart because they are priced apart.
    cache_read: int = 0
    cache_write: int = 0

    @property
    def total(self) -> int:
        return self.input + self.output
