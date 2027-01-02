from __future__ import annotations

from functools import cached_property
from pathlib import Path

import yaml

from app.application.marketplace_library.helper_code import HelperCode
from app.application.marketplace_library.library_root import LIBRARY_ROOT
from app.application.marketplace_library.library_standard import LibraryStandard
from app.domain import importance
from app.domain.technologies import Technology


class MarketplaceLibrary:
    """Reads the library's files: ``packs.yaml`` and
    ``standards/<subject>/<slug>.yaml`` (the folder only keeps them findable).

    Standards are written short, and filled out here: ``helpers`` names the
    helper files whose functions the code uses, ``languages``,
    ``technologies`` and ``labels`` stand for their criteria and suggested labels, and a test's ``files`` (path
    to text) stands for the mock ``list_files`` and ``get_file_content``."""

    EVENTS = ("push", "pull_request", "manual")

    def __init__(self, root: Path = LIBRARY_ROOT) -> None:
        self._root = root
        self._helpers = HelperCode(root / "helpers")

    @cached_property
    def standards(self) -> list[LibraryStandard]:
        return [self._standard(path) for path in sorted((self._root / "standards").glob("*/*.yaml"))]

    @cached_property
    def packs(self) -> list[dict]:
        """The bundles the API and the command line install by name; the
        Marketplace's pages go by label."""
        return yaml.safe_load((self._root / "packs.yaml").read_text())

    def _standard(self, path: Path) -> LibraryStandard:
        data = yaml.safe_load(path.read_text())
        criteria = data.get("criteria") or {"events": list(self.EVENTS)}
        if data.get("languages"):
            criteria = {**criteria, "languages": data["languages"]}
        if data.get("technologies"):
            criteria = {**criteria, "technologies": [Technology(name).value for name in data["technologies"]]}
        return LibraryStandard(
            slug=path.stem,
            name=data["name"],
            description=data["description"].strip(),
            code=self._helpers.inline(data["code"], data.get("helpers", [])),
            remediation=data.get("fix", "").strip(),
            recommended_importance=importance.parse(data.get("importance", importance.DEFAULT)).value,
            criteria=criteria,
            suggested_labels=data.get("labels", []),
            controls={k: [str(c) for c in v] for k, v in (data.get("controls") or {}).items()},
            references=data.get("references", []),
            test_cases=[self._test_case(case) for case in data.get("test_cases", [])],
        )

    @staticmethod
    def _test_case(case: dict) -> dict:
        """A test as the editor runs it. ``{name, files, passes, score}`` is
        the short form of ``{name, input, expected}``; ``applies: false``
        stands for a project with nothing for the standard to check."""
        if "files" not in case:
            return case
        files = {path: text or "" for path, text in case["files"].items()}
        expected = {"applicable": False} if case.get("applies") is False else {"passed": case["passes"]}
        if "score" in case:
            expected["score"] = case["score"]
        return {
            "name": case["name"],
            "input": {"list_files": list(files), "get_file_content": files, **case.get("input", {})},
            "expected": expected,
        }
