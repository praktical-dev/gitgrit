from __future__ import annotations

import re
from datetime import datetime, timezone

from app.domain.delivery import BranchPush

_SHA = re.compile(r"^[0-9a-f]{40}$")


def branch_push_from_payload(payload: dict) -> BranchPush | None:
    """The branch push a GitHub ``push`` webhook is about, or None when it
    lacks what a deployment needs: a branch ref, the commit left at its tip
    (not a deletion), and when it was pushed (``repository.pushed_at``,
    epoch seconds; a commit's own timestamp is when it was written, not
    shipped). Another platform's payload gives None, and waits for the
    hourly sync."""
    ref, sha = payload.get("ref") or "", payload.get("after") or ""
    pushed_at = (payload.get("repository") or {}).get("pushed_at")
    if not ref.startswith("refs/heads/") or payload.get("deleted") or not _SHA.match(sha) or set(sha) == {"0"}:
        return None
    if isinstance(pushed_at, bool) or not isinstance(pushed_at, (int, float)):
        return None
    return BranchPush(
        branch=ref.removeprefix("refs/heads/"), sha=sha,
        pushed_at=datetime.fromtimestamp(pushed_at, tz=timezone.utc),
    )
