from enum import StrEnum


class WorkspaceFact(StrEnum):
    """Something that is true of a member's workspace, or not yet: what a
    step asks for, and what later steps need."""

    HAS_STANDARDS = "has_standards"
    HAS_CONNECTION = "has_connection"
    HAS_PROJECT = "has_project"
    HAS_OWN_STANDARD = "has_own_standard"
    OWN_STANDARD_ATTACHED = "own_standard_attached"
    HAS_REPORT = "has_report"
    AGENT_CONNECTED = "agent_connected"
