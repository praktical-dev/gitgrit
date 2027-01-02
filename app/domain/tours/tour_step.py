from __future__ import annotations

from dataclasses import dataclass

from app.domain.tours.workspace_fact import WorkspaceFact


@dataclass(frozen=True)
class TourStep:
    """One step of a tour. With ``achieves`` it asks for something to be
    done; without, it only shows something. ``needs`` is what must be true
    before it makes sense."""

    key: str
    achieves: WorkspaceFact | None = None
    needs: frozenset[WorkspaceFact] = frozenset()

    @property
    def asks_for_action(self) -> bool:
        return self.achieves is not None

    def is_done(self, facts: frozenset[WorkspaceFact]) -> bool:
        return self.asks_for_action and self.achieves in facts

    def is_possible(self, facts: frozenset[WorkspaceFact]) -> bool:
        return self.needs <= facts
