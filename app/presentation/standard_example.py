from __future__ import annotations

from dataclasses import dataclass

from app.domain.models import Standard


@dataclass(frozen=True)
class StandardExample:
    """A standard the New Standard page can open with (``?example=<key>``),
    to change and save: the guided tour's starting point."""

    name: str
    description: str
    code: str
    events: tuple[str, ...]
    test_cases: tuple[dict, ...]

    @classmethod
    def named(cls, key: str) -> StandardExample | None:
        return {"runbook": RUNBOOK}.get(key)

    def as_standard(self) -> Standard:
        """Unsaved, for the form to start from."""
        return Standard(
            name=self.name,
            description=self.description,
            code=self.code,
            test_cases=list(self.test_cases),
        )


RUNBOOK = StandardExample(
    name="Has a runbook",
    description="Whoever is on call can find out how to run and restore this project.",
    code='''def evaluate(project, evidence):
    if "docs/runbook.md" in project.list_files():
        evidence.present("docs/runbook.md", claim="The project has a runbook")
        return {
            "passed": True,
            "score": 100,
            "message": "Runbook found",
            "details": {},
        }

    evidence.absent("docs/runbook.md", claim="The project has no runbook")
    return {
        "passed": False,
        "score": 0,
        "message": "Add a runbook at docs/runbook.md",
        "details": {},
    }
''',
    events=("push", "pull_request"),
    test_cases=(
        {
            "name": "With a runbook",
            "input": {"list_files": ["README.md", "docs/runbook.md"]},
            "expected": {"passed": True, "score": 100, "message": "Runbook found", "details": {}},
        },
        {
            "name": "Without one",
            "input": {"list_files": ["README.md"]},
            "expected": {
                "passed": False,
                "score": 0,
                "message": "Add a runbook at docs/runbook.md",
                "details": {},
            },
        },
    ),
)
