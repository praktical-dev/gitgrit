from enum import StrEnum


class StepOutcome(StrEnum):
    """What became of one step of a tour."""

    OPEN = ""
    DONE = "done"
    READ = "read"
    PUT_OFF = "put_off"
    ALREADY_DONE = "already_done"
    ENDED_HERE = "ended_here"
