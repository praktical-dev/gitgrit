from __future__ import annotations

from dataclasses import dataclass

# Who started a check that CI asked for (``gitgrit check``).
CHECK_REQUEST_TRIGGER = "gitgrit check"

# The webhook events that are a change to the code: a push, and a pull (or
# merge) request opened or updated. GitLab's merge requests arrive as
# ``pull_request``.
CHANGE_EVENTS = frozenset({"push", "pull_request"})


@dataclass(frozen=True)
class CheckOrigin:
    """What started a commit's check, as far as another request for the same
    commit cares: a check of a change (its push, its pull request, or CI
    asking) can stand in for another check of that change. A push and its
    pull request's webhook for one commit are one change, so they get one
    check (``CommitCheckRequest`` says when it answers). A manual or a
    scheduled check is a person's or a schedule's own run, and never
    stands in for one."""

    event_type: str
    triggered_by: str

    def checks_a_change(self) -> bool:
        return self.triggered_by == CHECK_REQUEST_TRIGGER or self.event_type in CHANGE_EVENTS
