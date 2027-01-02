from enum import StrEnum


class StopReason(StrEnum):
    """Why someone ended a tour early, in their own choice of these."""

    KNOWS_IT = "knows_it"
    NOT_NOW = "not_now"
    TOO_LONG = "too_long"
    DID_NOT_WORK = "did_not_work"

    @property
    def label(self) -> str:
        return {
            StopReason.KNOWS_IT: "I know my way around",
            StopReason.NOT_NOW: "Not now",
            StopReason.TOO_LONG: "Too long",
            StopReason.DID_NOT_WORK: "Something did not work",
        }[self]
