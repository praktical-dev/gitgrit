"""Evidence a standard records for its result, inside the sandbox.

A standard asks for it by naming a parameter ``evidence``::

    def evaluate(project, evidence):
        evidence.quote("Dockerfile", 1, claim="Base image is unpinned")   # text read for you
        evidence.present("LICENSE", claim="A license is committed")
        evidence.absent("**/.env", claim="No .env file is committed")

Each item points at an exact location and says which way it points,
``supports="pass"`` or ``"fail"`` (each method has the usual default: a
quote or an absent file is usually why a standard fails, a present file
why it passes). The runtime sends the items back with the result,
and GitGrit re-reads every location itself, outside the sandbox, before
anyone sees them: an item that does not match the file is shown as a
mismatch, whoever wrote it. Paths are project-relative unless
``repository=True``.

``ProjectContext`` notes what the run read (``Examined``), so a result also
shows the population it covered.
"""
from __future__ import annotations

from project_context import break_long_lines

MAX_ITEMS = 200


class EvidenceRecorder:
    def __init__(self, project=None):
        self._project = project
        self.items: list[dict] = []
        self.dropped = 0

    def attach(self, project) -> None:
        """Read quoted lines from ``project`` (a ``ProjectContext``)."""
        self._project = project

    def examined(self) -> dict:
        """What the run read, from its ``ProjectContext``."""
        return getattr(self._project, "examined", None) or {}

    def _add(self, item: dict) -> dict:
        if len(self.items) >= MAX_ITEMS:
            self.dropped += 1
            return item
        self.items.append(item)
        return item

    def quote(
        self,
        path: str,
        start_line: int,
        end_line: int | None = None,
        text: str | None = None,
        claim: str = "",
        supports: str = "fail",
        repository: bool = False,
    ) -> dict:
        """Lines ``start_line``..``end_line`` of ``path`` say ``text``. Leave
        ``text`` out to quote what the lines say (read from the project)."""
        end_line = end_line or start_line
        if text is None:
            text = self._read_lines(path, start_line, end_line, repository) or ""
        return self._add({
            "kind": "quote", "path": path, "start_line": start_line, "end_line": end_line,
            "quote": text, "claim": claim, "supports": supports,
            "scope": "repository" if repository else "project",
        })

    def find(
        self, path: str, text: str, claim: str = "", supports: str = "fail", repository: bool = False
    ) -> dict | None:
        """Quote the first lines of ``path`` holding ``text`` (one line, or
        several joined by newlines). None, and nothing recorded, when the
        file does not hold it."""
        content = self._content(path, repository)
        if content is None:
            return None
        wanted = text.split("\n")
        lines = content.split("\n")
        for i in range(len(lines) - len(wanted) + 1):
            if all(w.strip() in lines[i + j] for j, w in enumerate(wanted)):
                return self.quote(path, i + 1, i + len(wanted), text=text, claim=claim,
                                  supports=supports, repository=repository)
        return None

    def present(self, path: str, claim: str = "", supports: str = "pass", repository: bool = False) -> dict:
        """A file exists at ``path`` (a glob such as ``README*`` matches any)."""
        return self._presence("file_present", path, claim, supports, repository)

    def absent(self, path: str, claim: str = "", supports: str = "fail", repository: bool = False) -> dict:
        """No file exists at ``path`` (a glob matches none)."""
        return self._presence("file_absent", path, claim, supports, repository)

    def _presence(self, kind, path, claim, supports, repository) -> dict:
        return self._add({
            "kind": kind, "path": path, "claim": claim, "supports": supports,
            "scope": "repository" if repository else "project",
        })

    def cite(self, citation: dict, display_lines: bool = False) -> dict:
        """Record an item a model wrote (``llm.Citation`` as a dict). With
        ``display_lines`` its line numbers are read_file_lines' (long lines
        broken up) and are turned into the file's own first."""
        item = dict(citation)
        item.setdefault("kind", "quote")
        repository = item.get("scope") == "repository"
        if display_lines and item.get("kind") == "quote" and item.get("start_line"):
            mapped = self._file_lines(item["path"], item["start_line"], item.get("end_line"), repository)
            if mapped:
                item["start_line"], item["end_line"] = mapped
        return self._add(item)

    def _content(self, path, repository):
        if self._project is None:
            return None
        reader = self._project.get_repository_file_content if repository else self._project.get_file_content
        try:
            return reader(path)
        except Exception:
            return None

    def _read_lines(self, path, start, end, repository):
        content = self._content(path, repository)
        if content is None:
            return None
        return "\n".join(content.replace("\r\n", "\n").split("\n")[start - 1 : end])

    def _file_lines(self, path, start, end, repository):
        """Map read_file_lines' numbering (long lines broken) to the file's."""
        content = self._content(path, repository)
        if content is None:
            return None
        owner = []  # display line -> file line
        for number, line in enumerate(content.split("\n"), 1):
            owner += [number] * len(break_long_lines(line))
        try:
            return owner[int(start) - 1], owner[int(end or start) - 1]
        except (IndexError, ValueError, TypeError):
            return None

    def to_list(self) -> list[dict]:
        return list(self.items)
