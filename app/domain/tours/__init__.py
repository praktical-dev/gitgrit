"""The guided tours a new member of a workspace is offered.

Rules:
1. A member who can manage a workspace with no projects gets the setup tour:
   it ends with their own repository checked and their agent connected.
   Everyone else gets the teammate tour, which shows what is already there.
2. A step either shows something, and is over when the member moves on, or
   asks for something to be done, and is over when that is true of the
   workspace, however it came about.
3. A step is offered only when what it needs is there. A member may put off
   any step; the tour goes on with what is possible meanwhile, and returns to
   the one the rest is waiting for.
4. A tour is offered once. The member may end it at any point and start it
   again whenever they like.
"""
from app.domain.tours.run_result import RunResult
from app.domain.tours.step_outcome import StepOutcome
from app.domain.tours.stop_reason import StopReason
from app.domain.tours.tour import Tour
from app.domain.tours.tour_catalog import SETUP, TEAMMATE, TourCatalog
from app.domain.tours.tour_journal import TourJournal
from app.domain.tours.tour_rating import TourRating
from app.domain.tours.tour_status import TourStatus
from app.domain.tours.tour_step import TourStep
from app.domain.tours.workspace_fact import WorkspaceFact

__all__ = [
    "SETUP",
    "TEAMMATE",
    "RunResult",
    "StepOutcome",
    "StopReason",
    "Tour",
    "TourCatalog",
    "TourJournal",
    "TourRating",
    "TourStatus",
    "TourStep",
    "WorkspaceFact",
]
