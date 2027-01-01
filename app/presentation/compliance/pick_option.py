from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PickOption:
    """A standard or a project on the report form, picked by hand or by one
    of its groups (labels or stacks)."""

    id: str
    name: str
    note: str
    groups: tuple[tuple[str, str], ...]  # (id, name)
    picked: bool

    @property
    def group_ids(self) -> str:
        return " ".join(id for id, _ in self.groups)

    @property
    def search_text(self) -> str:
        return " ".join([self.name, self.note, *(name for _, name in self.groups)]).lower()
