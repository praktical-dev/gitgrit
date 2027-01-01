from __future__ import annotations

import json
from collections import Counter

MAX_DIRECTORIES = 40  # named in the note under a shortened list


class ToolResult:
    """What a tool returned, as the text the model gets.

    Every later turn sends it again, so it is as short as it can be: text goes
    in as it is (JSON would escape each newline and quote, which costs tokens
    and which weak models misread), lists one entry per line, and everything
    is cut at a limit, saying what was left out.
    """

    def __init__(self, value):
        self._value = value

    @property
    def summary(self) -> str:
        """A few words for the log, never the content."""
        if self._value is None:
            return "null"
        if isinstance(self._value, str):
            return f"{len(self._value)} chars"
        if isinstance(self._value, (list, tuple)):
            return f"{len(self._value)} items"
        if isinstance(self._value, dict):
            return f"{len(self._value)} keys"
        return type(self._value).__name__

    def text(self, limit: int, list_limit: int | None = None, hint: str = "") -> str:
        """``hint`` says how to get the rest of a text that was cut."""
        value = self._value
        if isinstance(value, (list, tuple)) and all(isinstance(v, str) for v in value):
            return self._lines(value, list_limit or limit)
        if isinstance(value, dict) and isinstance(value.get("lines"), list):
            # A page of a file: its lines as they are, under the rest.
            rest = {k: v for k, v in value.items() if k != "lines"}
            value = "\n".join([self._json(rest), *value["lines"]])
        text = value if isinstance(value, str) else self._json(value)
        if len(text) > limit:
            return f"{text[:limit]}\n…[truncated {len(text) - limit} chars{'; ' + hint if hint else ''}]"
        return text or "(empty)"

    @staticmethod
    def _json(value) -> str:
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)

    @staticmethod
    def _lines(entries, limit: int) -> str:
        """Whole entries up to the limit, then how many more each directory
        holds: the lists that get this long are paths."""
        used = shown = 0
        for entry in entries:
            if used + len(entry) > limit:
                break
            used += len(entry) + 1
            shown += 1
        hidden = entries[shown:]
        text = "\n".join(entries[:shown])
        if not hidden:
            return text or "(none)"
        counts = Counter(e.split("/", 1)[0] + "/" if "/" in e else "top level" for e in hidden)
        where = ", ".join(f"{name} ({n})" for name, n in counts.most_common(MAX_DIRECTORIES))
        return f"{text}\n…[{len(hidden)} more of {len(entries)} not shown, in: {where}]"
