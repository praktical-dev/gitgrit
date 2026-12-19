from __future__ import annotations

from dataclasses import dataclass

from app.domain.llm_standard import asks_for_llm


@dataclass(frozen=True)
class SandboxInput:
    """What one run's sandbox is given.

    Only a standard whose ``evaluate`` takes ``llm`` (read from its code, never
    run) gets the workspace's AI roles. Without them the sandbox never loads
    the model library, which took about ten seconds and 200 MB on every run of
    every standard in a workspace with AI set up, and the run gets a plain
    run's limits. A standard that asks for ``llm`` with no role set up still
    gets the sandbox's own message saying so."""

    config: dict
    uses_llm: bool

    @classmethod
    def for_standard(cls, input_config: dict, code: str) -> "SandboxInput":
        uses_llm = asks_for_llm(code)
        config = dict(input_config)
        if not uses_llm:
            config.pop("llm_roles", None)
        return cls(config=config, uses_llm=uses_llm)
