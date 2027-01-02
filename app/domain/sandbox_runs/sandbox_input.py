from __future__ import annotations

from dataclasses import dataclass

from app.domain.standards import StandardCode


@dataclass(frozen=True)
class SandboxInput:
    """What one run's sandbox is given.

    Only a standard whose ``evaluate`` takes ``llm`` (read from its code, never
    run) gets the workspace's AI roles. Any other run never sees the
    workspace's AI keys, and gets a plain run's limits. A standard that asks for ``llm`` with no role set up still
    gets the sandbox's own message saying so."""

    config: dict
    uses_llm: bool

    @classmethod
    def for_standard(cls, input_config: dict, code: str) -> "SandboxInput":
        uses_llm = StandardCode(code).uses_llm
        config = dict(input_config)
        if not uses_llm:
            config.pop("llm_roles", None)
        return cls(config=config, uses_llm=uses_llm)
