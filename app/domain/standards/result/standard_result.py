from __future__ import annotations

from dataclasses import dataclass, field

from app.domain.scoring.standard_run_status import StandardRunStatus


@dataclass(frozen=True)
class StandardResult:
    """One run's answer. A script returns one of::

        {"passed": bool, "score": 0-100, "message": str, "details": dict}
        {"applicable": False, "message": str}   # nothing here to check
    """

    status: StandardRunStatus
    score: int = 0
    message: str = ""
    details: dict = field(default_factory=dict)

    NO_RESULT = "The standard returned no result. evaluate() must return a dict with passed, score and message."

    @classmethod
    def of(cls, returned) -> StandardResult:
        """What ``returned`` means. An error beats "does not apply", which
        beats passed, so each result is exactly one thing."""
        if not isinstance(returned, dict):
            return cls.error(cls.NO_RESULT)
        details = returned.get("details") or {}
        message = str(returned.get("message") or "")
        if isinstance(details, dict) and details.get("error"):
            return cls(StandardRunStatus.ERROR, cls._score(returned), message, details)
        if returned.get("applicable") is False:
            return cls(StandardRunStatus.SKIPPED, 0, message, details)
        status = StandardRunStatus.PASSED if returned.get("passed") else StandardRunStatus.FAILED
        return cls(status, cls._score(returned), message, details)

    @classmethod
    def error(cls, message: str) -> StandardResult:
        return cls(StandardRunStatus.ERROR, 0, message, {"error": True})

    @classmethod
    def does_not_apply(cls, message: str) -> StandardResult:
        return cls(StandardRunStatus.SKIPPED, 0, message)

    @staticmethod
    def _score(returned: dict) -> int:
        try:
            return max(0, min(100, int(returned.get("score") or 0)))
        except (TypeError, ValueError, OverflowError):
            return 0
