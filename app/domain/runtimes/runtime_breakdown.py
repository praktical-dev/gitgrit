from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Callable

from app.domain.runtimes.run_record import RunRecord
from app.domain.runtimes.runtime_group import RuntimeGroup

AI = "AI"
NOT_AI = "Not AI"
NOT_RECORDED = "Not recorded"


@dataclass(frozen=True)
class RuntimeBreakdown:
    """Runs grouped one way, the groups that take the most run time first."""

    groups: tuple[RuntimeGroup, ...]

    @classmethod
    def by(cls, runs: list[RunRecord], key: Callable[[RunRecord], str]) -> "RuntimeBreakdown":
        grouped: dict[str, list[RunRecord]] = defaultdict(list)
        for run in runs:
            grouped[key(run)].append(run)
        groups = [RuntimeGroup.of(label, members) for label, members in grouped.items()]
        groups.sort(key=lambda g: (-g.runtime.total, g.label))
        return cls(groups=tuple(groups))

    @staticmethod
    def ai_label(run: RunRecord) -> str:
        if run.uses_llm is None:
            return NOT_RECORDED
        return AI if run.uses_llm else NOT_AI
