"""One thing a workspace role lets someone do, in words for people."""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.workspace_permissions import ROLES, VIEWER, Permission, lowest_role_for


@dataclass(frozen=True)
class RoleAbility:
    """``text`` completes "They can …". ``permission`` is what it takes;
    without one, ``least`` is the lowest role that may do it."""

    text: str
    permission: Permission | None = None
    least: str = VIEWER

    def is_given_to(self, role: str) -> bool:
        least = lowest_role_for(self.permission) if self.permission else self.least
        return ROLES.index(role) <= ROLES.index(least)
