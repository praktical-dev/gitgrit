from __future__ import annotations


class MapGuessingOff(Exception):
    """Guessing is turned off for the workspace, so nothing guesses, not even
    "Guess now" (rules 1 and 3)."""

    def __init__(self):
        super().__init__(
            "Dependency guessing is off for this workspace. Turn it on under "
            "Workspace Settings → Dependency map first."
        )

    @classmethod
    def check(cls, enabled: bool) -> None:
        """Raise unless guessing is on."""
        if not enabled:
            raise cls()
