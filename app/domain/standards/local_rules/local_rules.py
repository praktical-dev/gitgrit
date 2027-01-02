from __future__ import annotations

import ast
from dataclasses import asdict, dataclass, field

from app.domain.standards.code import ProjectMethod, StandardCode
from app.domain.standards.local_rules.forbidden_pattern import ForbiddenPattern


@dataclass
class LocalRules:
    """The files a standard reads and the patterns it refuses, as far as its
    code writes them out.

    Literals only: a path or pattern that is computed is left out, and turns
    the matching ``*_complete`` flag to False. ``locally_enforceable`` is no
    unless proven: the standard reads a file, and calls nothing that needs
    more than files (``ProjectMethod.works_on_one_file``)."""

    watched_files: list[str] = field(default_factory=list)
    forbidden_patterns: list[ForbiddenPattern] = field(default_factory=list)
    locally_enforceable: bool = False
    watched_files_complete: bool = True
    forbidden_patterns_complete: bool = True

    @classmethod
    def of(cls, code: str) -> LocalRules:
        rules = cls()
        tree = StandardCode(code).tree
        if tree is None:
            return rules
        calls = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if cls._is_on(node.func, "project"):
                    calls.add(node.func.attr)
                rules._note_call(node)
            elif isinstance(node, ast.Compare):
                rules._note_comparison(node)
        rules.locally_enforceable = ProjectMethod.GET_FILE_CONTENT in calls and all(
            call in set(ProjectMethod) and ProjectMethod(call).works_on_one_file for call in calls
        )
        return rules

    def to_dict(self) -> dict:
        return asdict(self)

    def _note_call(self, node: ast.Call) -> None:
        func = node.func
        if not isinstance(func, ast.Attribute) or not node.args:
            return
        literal = self._literal(node.args[0])
        if self._is_on(func, "project"):
            if func.attr != ProjectMethod.GET_FILE_CONTENT:
                return
            if literal is None:
                self.watched_files_complete = False
            else:
                self.watched_files.append(literal)
        elif (self._is_on(func, "re") and func.attr in ("search", "match")) or func.attr in ("startswith", "endswith"):
            if literal is None:
                self.forbidden_patterns_complete = False
            else:
                self.forbidden_patterns.append(ForbiddenPattern(kind=func.attr, value=literal))

    def _note_comparison(self, node: ast.Compare) -> None:
        """``"text" in content``, and ``not in``, which standards use to say
        the same. Chains (``a in b in c``) are left alone."""
        if len(node.ops) == 1 and isinstance(node.ops[0], (ast.In, ast.NotIn)):
            literal = self._literal(node.left)
            if literal is not None:
                self.forbidden_patterns.append(ForbiddenPattern(kind="in", value=literal))

    @staticmethod
    def _is_on(node: ast.AST, name: str) -> bool:
        return isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == name

    @staticmethod
    def _literal(node: ast.AST) -> str | None:
        return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None
