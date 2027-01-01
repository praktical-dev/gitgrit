from __future__ import annotations

from datetime import datetime

from app.domain.models import Evidence

CLAIM = (
    "kind", "supports", "claim", "scope", "path",
    "start_line", "end_line", "start_column", "end_column", "quote", "revision",
)
FOUND = (
    "state", "note", "observed",
    "observed_start_line", "observed_end_line", "observed_start_column", "observed_end_column",
    "context", "context_start_line", "content_sha256",
)


class EvidenceContent:
    """An evidence item as a report writes it down: the claim, and what
    GitGrit found when it read the place back, with the lines around it, so
    the proof stays in the report. The files an absent check looked through
    are named by count and hash; the list itself stays in GitGrit."""

    @staticmethod
    def of(evidence: Evidence) -> dict:
        found = {name: getattr(evidence, name) for name in FOUND}
        found["verified_at"] = evidence.verified_at.isoformat() if evidence.verified_at else None
        listing = evidence.listing
        found["files_checked"] = (
            {"id": str(listing.pk), "count": listing.total, "sha256": listing.sha256} if listing else None
        )
        return {
            "id": str(evidence.pk),
            **{name: getattr(evidence, name) for name in CLAIM},
            "verification": found,
        }

    @staticmethod
    def rows():
        """Evidence as ``of`` needs it, without the file lists' paths."""
        return Evidence.objects.select_related("listing").defer("listing__paths").order_by("ordinal")

    @staticmethod
    def read(data: dict) -> Evidence:
        """The item as it was written down, not saved, to show it again."""
        found = dict(data["verification"])
        verified_at = found.pop("verified_at")
        files_checked = found.pop("files_checked", None)
        return Evidence(
            id=data["id"],
            **{name: data[name] for name in CLAIM},
            **found,
            listing_id=files_checked["id"] if files_checked else None,
            verified_at=datetime.fromisoformat(verified_at) if verified_at else None,
        )
