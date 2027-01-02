from __future__ import annotations

from django.core.exceptions import ValidationError
from django.urls import reverse

from app.application import feedback
from app.domain.models import TourRun
from app.domain.tours import StopReason, TourRating

LONGEST_COMMENT = 2000


class TourOpinion:
    """What a member thought of a tour they closed: a rating when they
    finished it, a reason when they ended it, and a comment with either. The
    team hears about comments the way it hears about feedback."""

    def __init__(self, run: TourRun):
        self._run = run

    @classmethod
    def on(cls, user, run_id: str) -> TourOpinion | None:
        """On one of the user's own runs, still without an opinion."""
        try:
            mine = TourRun.objects.filter(pk=run_id, user=user).exclude(closed_as="")
        except ValidationError:
            return None
        run = mine.filter(rating=None, stop_reason="", comment="").first()
        return cls(run) if run else None

    def rate(self, raw_rating: str, comment: str) -> None:
        self._run.rating = TourRating.read(raw_rating)
        self._keep(comment, f"rated {self._run.rating} of 5" if self._run.rating else "finished")

    def explain(self, raw_reason: str, comment: str) -> None:
        reason = StopReason(raw_reason) if raw_reason in list(StopReason) else None
        self._run.stop_reason = reason or ""
        self._keep(comment, f"ended early ({reason.label})" if reason else "ended early")

    def _keep(self, comment: str, what: str) -> None:
        self._run.comment = comment.strip()[:LONGEST_COMMENT]
        self._run.save(update_fields=["rating", "stop_reason", "comment"])
        if self._run.comment:
            feedback.tell_team(
                email=self._run.user.email or "",
                workspace=self._run.tenant.slug if self._run.tenant else "",
                body=f"Guided tour, {what}: {self._run.comment}",
                review_path=reverse("admin_dashboard") + "#section-tours",
            )
