from enum import StrEnum


class StandardParameter(StrEnum):
    """What ``evaluate`` may ask for after the project, by naming it."""

    LLM = "llm"  # the workspace's AI models, by role
    LOG = "log"  # writes to the run's log
    EVIDENCE = "evidence"  # records the places the result rests on
