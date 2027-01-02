from __future__ import annotations

import ast
from dataclasses import dataclass
from functools import cached_property

from app.domain.standards.code.project_method import ProjectMethod
from app.domain.standards.code.standard_parameter import StandardParameter
from app.domain.standards.invalid_standard import InvalidStandard


@dataclass(frozen=True)
class StandardCode:
    """A standard's Python source."""

    ENTRY_POINT = "evaluate"

    source: str

    def check(self) -> None:
        """Raises ``InvalidStandard`` when the script could not run: it does
        not parse, has no ``evaluate(project)``, or asks for something that
        does not exist."""
        try:
            ast.parse(self.source or "", filename="<standard>")
        except (SyntaxError, ValueError) as e:
            raise InvalidStandard(f"Syntax error in standard code: {e}") from e
        if self._evaluate is None:
            raise InvalidStandard("Standard code must define an evaluate(project) function")
        if not self._evaluate.args.args:
            raise InvalidStandard("evaluate() must accept at least one argument (project)")
        if unknown := [p for p in self._required_parameters if p not in set(StandardParameter)]:
            raise InvalidStandard(
                f"evaluate() asks for “{unknown[0]}”. After the project it can ask for: {', '.join(StandardParameter)}"
            )
        if unknown := self.project_calls - set(ProjectMethod) - self._guarded_names:
            raise InvalidStandard(
                f"A project has no {sorted(unknown)[0]}(). A standard can call: {', '.join(ProjectMethod)}"
            )

    @property
    def uses_llm(self) -> bool:
        """It asks for the AI models, so it spends tokens."""
        return StandardParameter.LLM in self.parameters

    @property
    def parameters(self) -> list[str]:
        """Every parameter of ``evaluate``, the project first."""
        if self._evaluate is None:
            return []
        return [a.arg for a in self._evaluate.args.args + self._evaluate.args.kwonlyargs]

    @cached_property
    def project_calls(self) -> set[str]:
        """The methods it calls on what its ``evaluate`` calls the project."""
        if self._evaluate is None or not self._evaluate.args.args:
            return set()
        project = self._evaluate.args.args[0].arg
        return {
            node.func.attr
            for node in ast.walk(self._evaluate)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == project
        }

    @cached_property
    def tree(self) -> ast.Module | None:
        """The parsed source; None when it is no Python."""
        try:
            return ast.parse(self.source or "", filename="<standard>")
        except (SyntaxError, ValueError):
            return None

    @cached_property
    def _evaluate(self) -> ast.FunctionDef | None:
        nodes = ast.walk(self.tree) if self.tree else ()
        return next((n for n in nodes if isinstance(n, ast.FunctionDef) and n.name == self.ENTRY_POINT), None)

    @property
    def _required_parameters(self) -> list[str]:
        """After the project, without the ones that have a default."""
        args = self._evaluate.args
        positional = args.args[1:len(args.args) - len(args.defaults)]
        return [a.arg for a in positional] + [
            a.arg for a, default in zip(args.kwonlyargs, args.kw_defaults) if default is None
        ]

    @cached_property
    def _guarded_names(self) -> set[str]:
        """Names it asks about first, as in ``hasattr(project, "name")``."""
        return {
            node.args[1].value
            for node in ast.walk(self.tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id in ("hasattr", "getattr") and len(node.args) > 1
            and isinstance(node.args[1], ast.Constant)
        }
