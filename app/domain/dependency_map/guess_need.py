from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GuessNeed:
    """Whether a project is guessed again now, and why (rules 2 and 3)."""

    guess: bool
    reason: str

    @classmethod
    def of(cls, head: str, last_read: str, last_ok: bool, forced: bool = False) -> GuessNeed:
        """``head``: the commit the default branch is at ("" when the
        platform cannot say). ``last_read``: the commit the last guess read
        ("" when none did). ``last_ok``: the last guess succeeded."""
        if forced:
            return cls(True, "asked for now")
        if not head:
            return cls(False, "the platform cannot say which commit the default branch is at")
        if not last_read:
            return cls(True, "never guessed")
        if not last_ok:
            return cls(True, "the last guess failed")
        if head != last_read:
            return cls(True, f"the default branch moved from {last_read[:7]} to {head[:7]}")
        return cls(False, f"unchanged since {last_read[:7]}")
