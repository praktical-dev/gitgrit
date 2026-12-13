"""Evidence a standard records for its result, inside the sandbox.

A standard asks for it by naming a parameter ``evidence``::

    def evaluate(project, evidence):
        evidence.quote("Dockerfile", 1, claim="Base image is unpinned")   # the whole line, read for you
        evidence.quote("Dockerfile", 1, text="node:latest", claim="...")  # just that text: its span is found
        evidence.span("Dockerfile", (1, 6), (1, 17), claim="...")         # two cursors: line, column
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

A quote's span is two cursors, start and end, each (line, column), counting
from 1 the way an editor shows a cursor; the end cursor sits just after the
last character. ``quote`` finds the span of ``text`` on its lines itself.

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
        start_column: int | None = None,
        end_column: int | None = None,
    ) -> dict:
        """Lines ``start_line``..``end_line`` of ``path`` say ``text``. Leave
        ``text`` out to quote what the lines say (read from the project).
        With ``text``, its exact span on those lines is found and cited; or
        name the columns yourself."""
        end_line = end_line or start_line
        content = self._content(path, repository)
        if text is None:
            if start_column is not None and end_column is not None and content is not None:
                text = _extract(content, start_line, start_column, end_line, end_column) or ""
            else:
                text = self._read_lines(path, start_line, end_line, repository) or ""
        elif start_column is None and content is not None:
            span = _find(content, text, start_line, end_line)
            if span:
                start_line, start_column, end_line, end_column = span
        item = {
            "kind": "quote", "path": path, "start_line": start_line, "end_line": end_line,
            "quote": text, "claim": claim, "supports": supports,
            "scope": "repository" if repository else "project",
        }
        if start_column is not None and end_column is not None:
            item.update(start_column=start_column, end_column=end_column)
        return self._add(item)

    def span(
        self, path: str, start: tuple, end: tuple, claim: str = "", supports: str = "fail", repository: bool = False
    ) -> dict:
        """The text between two cursors, ``start`` and ``end``, each
        ``(line, column)``; the end cursor sits just after the last character."""
        return self.quote(path, start[0], end[0], claim=claim, supports=supports, repository=repository,
                          start_column=start[1], end_column=end[1])

    def find(
        self, path: str, text: str, claim: str = "", supports: str = "fail", repository: bool = False
    ) -> dict | None:
        """Quote the first lines of ``path`` holding ``text`` (one line, or
        several joined by newlines). None, and nothing recorded, when the
        file does not hold it."""
        content = self._content(path, repository)
        if content is None:
            return None
        span = _find(content, text)
        if span:
            return self.quote(path, span[0], span[2], text=text, claim=claim, supports=supports,
                              repository=repository, start_column=span[1], end_column=span[3])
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
            mapped = self._file_positions(item, repository)
            if mapped:
                item.update(mapped)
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

    def _file_positions(self, item, repository):
        """Map read_file_lines' numbering (long lines broken into pieces) to
        the file's lines, and a column within a piece to the line's."""
        content = self._content(item["path"], repository)
        if content is None:
            return None
        owner = []  # display line -> (file line, column the piece starts at - 1)
        for number, line in enumerate(content.split("\n"), 1):
            offset = 0
            for piece in break_long_lines(line):
                owner.append((number, offset))
                offset += len(piece)
        try:
            start = owner[int(item["start_line"]) - 1]
            end = owner[int(item.get("end_line") or item["start_line"]) - 1]
        except (IndexError, ValueError, TypeError):
            return None
        mapped = {"start_line": start[0], "end_line": end[0]}
        if item.get("start_column") and item.get("end_column"):
            try:
                mapped["start_column"] = start[1] + int(item["start_column"])
                mapped["end_column"] = end[1] + int(item["end_column"])
            except (ValueError, TypeError):
                pass
        elif item.get("quote"):
            span = _find(content, item["quote"], start[0], end[0])
            if span:
                mapped.update(start_line=span[0], start_column=span[1], end_line=span[2], end_column=span[3])
        return mapped

    def to_list(self) -> list[dict]:
        return list(self.items)


def _extract(content, start_line, start_column, end_line, end_column):
    """The text between two cursors (1-based, end exclusive), or None."""
    lines = content.replace("\r\n", "\n").split("\n")
    try:
        if start_line == end_line:
            return lines[start_line - 1][start_column - 1 : end_column - 1]
        middle = lines[start_line : end_line - 1]
        return "\n".join([lines[start_line - 1][start_column - 1 :], *middle, lines[end_line - 1][: end_column - 1]])
    except IndexError:
        return None


def _find(content, text, first_line=None, last_line=None):
    """``(start_line, start_column, end_line, end_column)`` of the first exact
    ``text`` in ``content`` (on lines ``first_line``..``last_line`` when given)."""
    needle = text.replace("\r\n", "\n").strip("\n")
    if not needle:
        return None
    lines = content.replace("\r\n", "\n").split("\n")
    first = first_line or 1
    window = "\n".join(lines[first - 1 : last_line or len(lines)])
    index = window.find(needle)
    if index < 0:
        return None

    def cursor(i):
        before = window[:i]
        return first + before.count("\n"), i - (before.rfind("\n") + 1) + 1

    (sl, sc), (el, ec) = cursor(index), cursor(index + len(needle))
    return sl, sc, el, ec
