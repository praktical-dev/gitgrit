from enum import StrEnum


class TourStatus(StrEnum):
    """Where a member is with their tour. ``NOT_OFFERED`` is also every
    member from before there were tours."""

    NOT_OFFERED = ""
    RUNNING = "running"
    ENDED = "ended"
    FINISHED = "finished"
