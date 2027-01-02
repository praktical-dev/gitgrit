from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from app.domain.standards.filters.filter_subject import FilterSubject
from app.domain.standards.filters.standard_filter import StandardFilter

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class BranchFilter(StandardFilter):
    """The branches or tags it is for, as a regular expression. A pull request
    is judged by the branch it goes into. A change with no branch passes."""

    _PREFIX = re.compile(r"^refs/(heads|tags)/")
    _REGEX_CHARACTERS = re.compile(r"[*+?()\[\]{}|\\]")

    pattern: str = ""

    def lets_through(self, subject: FilterSubject) -> bool:
        name = self.name_of(subject.target_ref or subject.ref)
        if not self.pattern or not name:
            return True
        try:
            return bool(re.search(self.pattern, name))
        except re.error:
            logger.warning("Invalid ref regex %r", self.pattern)
            return False

    @property
    def one_branch(self) -> str:
        """The branch or tag it names literally: ``main`` and ``^main$`` both
        name ``main``. Empty when there is no filter or it is a pattern
        (``^release/.*``): runs then read the default branch."""
        name = self.pattern.strip().removeprefix("^").removesuffix("$")
        return "" if self._REGEX_CHARACTERS.search(name) else name

    @classmethod
    def name_of(cls, ref: str | None) -> str:
        """A webhook's ref without its refs/heads/ or refs/tags/ prefix."""
        return cls._PREFIX.sub("", ref or "")
