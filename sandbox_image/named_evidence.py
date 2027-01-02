"""Evidence from the places a standard's own findings name.

A standard that lists what it found as text ("app/a.py:12: no timeout") has
already said where to look. It may return that text as its evidence, and this
turns each into an item GitGrit can check::

    return {..., "evidence": [
        {"kind": "named", "text": "app/a.py:12: no timeout"},   # the line, quoted
        {"kind": "named", "text": "app/a.py:12: a key", "quote": False},  # only that the file is there
        {"kind": "read", "claim": "No timeout is missing"},     # the files this run read
        {"kind": "missing", "globs": ["renovate.json"], "claim": "..."},  # no such file, in any case or folder
    ]}

An item with ``"fallback": True`` counts only when nothing was recorded
before it. Text that names no file of the project cites nothing. Say ``"quote": False``
where the line may hold a secret: a quoted line is stored and shown.
"""
from __future__ import annotations

import fnmatch
import re

MAX_FILES = 20


class NamedEvidence:
    def __init__(self, recorder, project) -> None:
        self._recorder = recorder
        self._project = project
        self._files: dict[bool, set[str]] = {}

    def record(self, item: dict, supports: str) -> bool:
        """Record what ``item`` stands for; False when it is an ordinary
        item, for the recorder to take as it is."""
        kinds = {"named": self._named, "read": self._read, "missing": self._missing}
        take = kinds.get(item.get("kind"))
        if item.get("fallback") and self._recorder.items:
            return take is not None
        if take:
            take(item, str(item.get("supports") or supports))
        return bool(take)

    def _named(self, item, supports) -> None:
        text = str(item.get("text") or "")
        path, line, rest = self._place(text)
        if path is None:
            return
        repository = self._is_repository(path)
        claim = str(item.get("claim") or "")
        claim = f"{claim}: {rest}" if claim and rest else claim or rest or path
        if line and item.get("quote", True) and self._has_text(path, line, repository):
            self._recorder.quote(path, line, claim=claim, supports=supports, repository=repository)
        else:
            self._recorder.present(path, claim=claim, supports=supports, repository=repository)

    def _read(self, item, supports) -> None:
        for label in self._project.examined["read"][:MAX_FILES]:
            repository = label.startswith("/")
            path = label.lstrip("/")
            if path in self._listed(repository):
                self._recorder.present(path, claim=f"Read: {item.get('claim') or path}", supports=supports, repository=repository)

    def _missing(self, item, supports) -> None:
        for glob in list(item.get("globs") or [])[:MAX_FILES]:
            name = _any_case(str(glob).removeprefix("*/"))
            # Anywhere at all; else exactly that name, at the root and in a folder.
            for patterns in ([f"*{name}"], [name, f"*/{name}"]):
                # None in the whole repository says more than none in this project.
                wide = next((r for r in (True, False) if not any(self._matches(p, r) for p in patterns)), None)
                if wide is not None:
                    for pattern in patterns:
                        self._recorder.absent(pattern, claim=str(item.get("claim") or f"No {glob}"), supports=supports, repository=wide)
                    break

    def _place(self, text: str) -> tuple[str | None, int | None, str]:
        """The file ``text`` starts with, its line, and the rest."""
        found = re.match(r"(.+?):(\d+)(?::\s*(.*))?$", text, re.S)
        if found and self._known(found.group(1)):
            return found.group(1), int(found.group(2)), found.group(3) or ""
        path, _, rest = text.partition(": ")
        if self._known(path):
            return path, None, rest
        return None, None, ""

    def _has_text(self, path, line, repository) -> bool:
        reader = self._project.get_repository_file_content if repository else self._project.get_file_content
        lines = (reader(path) or "").replace("\r\n", "\n").split("\n")
        return 0 < line <= len(lines) and bool(lines[line - 1].strip())

    def _is_repository(self, path) -> bool:
        """Which of the two a path belongs to: where it was read, else the
        project when it is there."""
        read = self._project.examined["read"]
        if path in read:
            return False
        return f"/{path}" in read or path not in self._listed(False)

    def _known(self, path) -> bool:
        return path in self._listed(False) or path in self._listed(True)

    def _matches(self, pattern, repository) -> bool:
        return any(fnmatch.fnmatchcase(f, pattern) for f in self._listed(repository))

    def _listed(self, repository: bool) -> set[str]:
        if repository not in self._files:
            lister = self._project.list_repository_files if repository else self._project.list_files
            self._files[repository] = set(lister())
        return self._files[repository]


def _any_case(glob: str) -> str:
    return "".join(f"[{c.upper()}{c.lower()}]" if c.isalpha() else c for c in glob)
