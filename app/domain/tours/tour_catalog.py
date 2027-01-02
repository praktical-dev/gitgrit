from __future__ import annotations

from app.domain.tours.tour import Tour
from app.domain.tours.tour_step import TourStep
from app.domain.tours.workspace_fact import WorkspaceFact as Fact

# Standards come before the connection: GitHub sends people straight back to
# Add Project, where there must be something to attach.
SETUP = Tour(
    "setup",
    (
        TourStep("menu"),
        TourStep("standards", achieves=Fact.HAS_STANDARDS),
        TourStep("connect", achieves=Fact.HAS_CONNECTION),
        TourStep("project", achieves=Fact.HAS_PROJECT, needs=frozenset({Fact.HAS_CONNECTION})),
        TourStep("result", needs=frozenset({Fact.HAS_PROJECT})),
        TourStep("write", achieves=Fact.HAS_OWN_STANDARD),
        TourStep(
            "attach",
            achieves=Fact.OWN_STANDARD_ATTACHED,
            needs=frozenset({Fact.HAS_PROJECT, Fact.HAS_OWN_STANDARD}),
        ),
        TourStep("report", achieves=Fact.HAS_REPORT, needs=frozenset({Fact.HAS_PROJECT})),
        TourStep("agent", achieves=Fact.AGENT_CONNECTED),
        # Last, when its instruments have something to show.
        TourStep("dashboard", needs=frozenset({Fact.HAS_PROJECT})),
        # Not over while there is nothing GitGrit checks.
        TourStep("finish", needs=frozenset({Fact.HAS_PROJECT})),
    ),
)

TEAMMATE = Tour(
    "teammate",
    (
        TourStep("menu"),
        TourStep("dashboard", needs=frozenset({Fact.HAS_PROJECT})),
        TourStep("projects"),
        TourStep("result", needs=frozenset({Fact.HAS_PROJECT})),
        TourStep("library"),
        TourStep("reports"),
        TourStep("agent", achieves=Fact.AGENT_CONNECTED),
        TourStep("finish"),
    ),
)


class TourCatalog:
    """Every tour, and which one a member gets (rule 1)."""

    _by_key = {tour.key: tour for tour in (SETUP, TEAMMATE)}

    @classmethod
    def every(cls) -> tuple[Tour, ...]:
        return tuple(cls._by_key.values())

    @classmethod
    def named(cls, key: str) -> Tour | None:
        return cls._by_key.get(key)

    @staticmethod
    def for_member(*, manages: bool, has_projects: bool) -> Tour:
        return SETUP if manages and not has_projects else TEAMMATE
