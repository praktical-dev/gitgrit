from __future__ import annotations

from collections.abc import Iterable
from functools import cache
from pathlib import Path

import yaml

from app.application.marketplace_library.library_label import LibraryLabel
from app.application.marketplace_library.library_root import LIBRARY_ROOT


class LabelCatalogue:
    """The labels of ``labels.yaml``, in its order: broad ones first."""

    def __init__(self, labels: Iterable[LibraryLabel]) -> None:
        self.labels = tuple(labels)
        self._positions = {label.name: i for i, label in enumerate(self.labels)}

    @classmethod
    def read(cls, path: Path) -> "LabelCatalogue":
        return cls(LibraryLabel(**data) for data in yaml.safe_load(path.read_text()))

    def get(self, name: str) -> LibraryLabel | None:
        position = self._positions.get(name.strip().lower())
        return None if position is None else self.labels[position]

    @property
    def pictured(self) -> tuple[LibraryLabel, ...]:
        return tuple(label for label in self.labels if label.picture)

    def picture_for(self, names: Iterable[str]) -> LibraryLabel | None:
        """Of a standard's labels, the one whose picture stands for it: the
        most specific, so a Docker standard about security shows Docker."""
        known = [label for label in map(self.get, names) if label and label.picture]
        return max(known, key=lambda label: self._positions[label.name], default=None)


@cache
def label_catalogue() -> LabelCatalogue:
    """The library's own; its file only changes with a release."""
    return LabelCatalogue.read(LIBRARY_ROOT / "labels.yaml")
