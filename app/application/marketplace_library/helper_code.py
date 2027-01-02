from __future__ import annotations

import ast
import re
from functools import cached_property
from pathlib import Path


class HelperCode:
    """The functions library standards share, one file per subject.

    An installed standard is a single script its workspace can read and edit,
    so there is nothing for it to import: ``inline`` writes out, under the
    standard's own code, just the helpers it uses."""

    HEADING = "# --- Shared helpers, the same in every standard that uses them ---"

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def inline(self, code: str, names: list[str]) -> str:
        """``code`` followed by what it uses from the helper files ``names``
        (and from the files those need)."""
        if not names:
            return code
        imports, used = [], []
        wanted = self._names_in(ast.parse(code))
        definitions = [d for name in self._with_needs(names) for d in self._definitions(name)]
        # Helpers use helpers: keep going until nothing new is asked for.
        while True:
            new = [d for d in definitions if d not in used and d[0] & wanted]
            if not new:
                break
            for definition in new:
                used.append(definition)
                wanted |= self._names_in(ast.parse(definition[1]))
        for name in self._with_needs(names):
            imports += [line for bound, line in self._imports(name) if bound & wanted and line not in imports]
        body = [source for _, source in sorted(used, key=definitions.index)]
        own_imports = {line.strip() for line in code.split("\n")}
        imports = [line for line in imports if line not in own_imports]
        parts = [code.rstrip(), "", "", self.HEADING]
        if imports:
            parts += ["\n".join(imports), ""]
        return "\n".join(parts) + "\n" + "\n\n\n".join(body) + "\n"

    def _with_needs(self, names: list[str]) -> list[str]:
        ordered: list[str] = []

        def add(name: str) -> None:
            for needed in self._needs(name):
                add(needed)
            if name not in ordered:
                ordered.append(name)

        for name in names:
            add(name)
        return ordered

    def _needs(self, name: str) -> list[str]:
        found = re.match(r"# needs: (.+)", self._sources[name])
        return [n.strip() for n in found.group(1).split(",")] if found else []

    def _definitions(self, name: str) -> list[tuple[frozenset[str], str]]:
        """(the names it defines, its source) for each top-level statement
        that isn't an import, comments above it included."""
        source = self._sources[name]
        lines = source.split("\n")
        out = []
        for node in ast.parse(source).body:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                continue
            first = min([node.lineno, *(d.lineno for d in getattr(node, "decorator_list", []))])
            while first > 1 and lines[first - 2].startswith("#") and not lines[first - 2].startswith("# needs:"):
                first -= 1
            out.append((self._defined_by(node), "\n".join(lines[first - 1:node.end_lineno])))
        return out

    def _imports(self, name: str) -> list[tuple[frozenset[str], str]]:
        return [
            (frozenset((a.asname or a.name).split(".")[0] for a in node.names), ast.unparse(node))
            for node in ast.parse(self._sources[name]).body
            if isinstance(node, (ast.Import, ast.ImportFrom))
        ]

    @staticmethod
    def _defined_by(node: ast.stmt) -> frozenset[str]:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            return frozenset({node.name})
        if isinstance(node, ast.Assign):
            return frozenset(t.id for t in node.targets if isinstance(t, ast.Name))
        # A statement such as Loader.add_constructor(...) goes with the class it sets up.
        return frozenset(n.id for n in ast.walk(node) if isinstance(n, ast.Name))

    @staticmethod
    def _names_in(tree: ast.AST) -> set[str]:
        return {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}

    @cached_property
    def _sources(self) -> dict[str, str]:
        return {path.stem: path.read_text() for path in sorted(self._folder.glob("*.py"))}
