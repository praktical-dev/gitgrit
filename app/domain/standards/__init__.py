"""What a standard is. Start here: each rule has one class, named beside it.

A standard is a Python script that looks at a project and answers whether it
holds something the workspace wants to be true.

1. **Definition** (``StandardDefinition``). A standard has a name, code,
   filters, test cases and references to read more. A definition that breaks a
   rule below is refused when it is saved (``InvalidStandard``), not when it
   first runs.

2. **Code** (``code.StandardCode``). It defines ``evaluate(project)``. Next to
   the project it may ask for ``llm``, ``log`` and ``evidence``, by name
   (``code.StandardParameter``). Asking for ``llm`` is what makes it an AI
   standard: only those get the workspace's AI keys and spend its budget.

3. **What it may use** (``code.ProjectMethod``). Of the project it may call
   the methods listed there and nothing else. They only read.

4. **Filters** (``filters.StandardFilters``) decide, before anything runs,
   whether it is for a project and a change. Each is a class with one
   question, and all must say yes:

   - ``EventFilter``: is it for this kind of event? A manual run always is.
   - ``BranchFilter``: is it for this branch or tag?
   - ``LanguageFilter``: does the project use one of its languages?
   - ``TechnologyFilter``: does the project use one of its technologies?

   A filter left empty lets everything through. A standard that is filtered
   out does not run, has no result, and does not touch the score.

5. **Result** (``result.StandardResult``). It passed, failed, errored, or
   *does not apply*: the filters let it through, and inside it found nothing
   that it is about (the project has Kubernetes, but no CronJobs). That last
   one counts neither for nor against the project. A script that breaks, or
   returns something that is no result, errored: it never passes by accident.

6. **Verification** (``StandardTestCase``, ``app.domain.evidence``). Its test
   cases say what it must answer for given files. In a real run it cites the
   places its answer rests on, and GitGrit re-reads them itself.

7. **Local rules** (``local_rules.LocalRules``): the part of a standard an
   editor or agent can hold a file to while it is being written, read from the
   code without running it.

How results become a commit's score is ``app.domain.scoring``; how much a
standard weighs on a project is ``app.domain.importance``; what a project uses
is ``app.domain.technologies``.
"""
from app.domain.standards.code import ProjectMethod, StandardCode, StandardParameter
from app.domain.standards.filters import (
    BranchFilter,
    EventFilter,
    FilterSubject,
    LanguageFilter,
    StandardFilter,
    StandardFilters,
    TechnologyFilter,
)
from app.domain.standards.invalid_standard import InvalidStandard
from app.domain.standards.local_rules import ForbiddenPattern, LocalRules
from app.domain.standards.result import StandardResult
from app.domain.standards.standard_definition import StandardDefinition
from app.domain.standards.standard_references import InvalidReference, StandardReferences
from app.domain.standards.standard_runner import StandardRunner
from app.domain.standards.standard_test_case import StandardTestCase

__all__ = [
    "BranchFilter",
    "EventFilter",
    "FilterSubject",
    "ForbiddenPattern",
    "InvalidReference",
    "InvalidStandard",
    "LanguageFilter",
    "LocalRules",
    "ProjectMethod",
    "StandardCode",
    "StandardDefinition",
    "StandardFilter",
    "StandardFilters",
    "StandardParameter",
    "StandardReferences",
    "StandardResult",
    "StandardRunner",
    "StandardTestCase",
    "TechnologyFilter",
]
