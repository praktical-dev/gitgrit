from __future__ import annotations

from dataclasses import dataclass
from math import ceil


@dataclass(frozen=True)
class Spread:
    """Count, median, 90th percentile, max and total of some numbers (seconds,
    usually). Empty when there are none: no number is made up."""

    count: int
    median: float | None
    p90: float | None
    max: float | None
    total: float

    @classmethod
    def of(cls, values) -> "Spread":
        numbers = sorted(v for v in values if v is not None)
        if not numbers:
            return cls(count=0, median=None, p90=None, max=None, total=0.0)
        return cls(
            count=len(numbers),
            median=cls._nearest_rank(numbers, 0.5),
            p90=cls._nearest_rank(numbers, 0.9),
            max=numbers[-1],
            total=sum(numbers),
        )

    @staticmethod
    def _nearest_rank(numbers: list[float], share: float) -> float:
        """The nearest-rank percentile: a value that actually occurred."""
        return numbers[max(0, ceil(share * len(numbers)) - 1)]
