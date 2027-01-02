from enum import StrEnum


class StandardRunStatus(StrEnum):
    """The status of one standard's run on a commit, as stored on
    ``StandardExecution.status``."""

    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"
    ERROR = "error"
    # It found nothing in the project it is about: no result to weigh.
    SKIPPED = "skipped"

    @property
    def is_finished(self) -> bool:
        """The run is over with an outcome: it passed, failed, errored, or
        found that the standard does not apply."""
        return self is not StandardRunStatus.RUNNING
