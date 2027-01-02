from __future__ import annotations

from collections.abc import Iterable
from functools import cache
from pathlib import Path

import yaml

from app.application.marketplace_library.library_label import LibraryLabel
from app.application.marketplace_library.library_root import LIBRARY_ROOT


class LabelCatalogue:
    """The labels of ``labels.yaml``, in its order."""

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

    def picture_path(self, name: str, chosen: str = "") -> str:
        """The picture of the label ``name``, as a static file: the one its
        workspace chose (the name of a pictured label), or else its own here.
        Blank without either."""
        own, borrowed = self.get(name), self.get(chosen)
        label = borrowed if borrowed and borrowed.picture else own
        return label.picture_path if label else ""


@cache
def label_catalogue() -> LabelCatalogue:
    """The library's own; its file only changes with a release."""
    return LabelCatalogue.read(LIBRARY_ROOT / "labels.yaml")
