from __future__ import annotations

from dataclasses import dataclass

from app.domain.sandbox_runs.run_limits import RunLimits


@dataclass(frozen=True)
class SandboxLimits:
    """The limits in force: a plain run's, and an AI run's (a standard whose
    ``evaluate`` takes ``llm``). An AI run loads the model library and talks to
    a model several times, so it gets more memory and time."""

    plain: RunLimits
    ai: RunLimits

    def for_run(self, uses_llm: bool) -> RunLimits:
        return self.ai if uses_llm else self.plain
