from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EvidenceLimits:
    """How much evidence one run keeps (rule 5)."""

    max_items: int = 200
    max_quote_chars: int = 4000
    max_claim_chars: int = 1000
    max_path_chars: int = 1024
    max_span_lines: int = 200
    # How many matching paths a present/absent check records.
    max_matches: int = 20


LIMITS = EvidenceLimits()
