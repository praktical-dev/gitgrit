from dataclasses import dataclass
from typing import Literal

PredicateKind = Literal["search", "match", "startswith", "endswith", "in"]


@dataclass
class ForbiddenPattern:
    """Text a file must not contain, and how the standard looks for it."""

    kind: PredicateKind
    value: str
