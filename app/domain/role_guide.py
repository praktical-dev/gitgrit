"""What each workspace role can do, explained to whoever picks one.

The words are here; who may do what comes from ``workspace_permissions``, so
the explanation can't drift from what is enforced. Pure Python (no Django).
"""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.role_ability import RoleAbility
from app.domain.workspace_permissions import (
    ADMIN,
    MAINTAINER,
    MEMBER,
    OWNER,
    ROLE_LABELS,
    ROLES,
    VIEWER,
    Permission,
)

# From what everyone may do to what only owners may.
ABILITIES = (
    RoleAbility("See all projects, results and reports"),
    RoleAbility("Run checks", Permission.RUN_CHECKS),
    RoleAbility("Add and edit projects", Permission.SET_UP_PROJECTS),
    RoleAbility("Attach standards to projects", Permission.ATTACH_STANDARDS),
    RoleAbility("Write, change and delete standards", Permission.MANAGE_STANDARDS),
    RoleAbility("Detach standards, change their importance and schedule", Permission.MANAGE_ATTACHMENTS),
    RoleAbility("Remove projects", Permission.DELETE_PROJECTS),
    RoleAbility("Create, change and delete stacks", Permission.MANAGE_STACKS),
    RoleAbility("Create, change and delete reports", Permission.MANAGE_REPORTS),
    RoleAbility("Manage Git platform connections", Permission.MANAGE_CONNECTIONS),
    RoleAbility("Manage AI providers and budgets", Permission.MANAGE_AI),
    RoleAbility("Change workspace settings", Permission.MANAGE_SETTINGS),
    RoleAbility("Create and revoke workspace API tokens", Permission.MANAGE_TOKENS),
    RoleAbility("Invite, change and remove people, except owners", Permission.MANAGE_PEOPLE),
    # Rules about people, kept by app.domain.workspace_roles.
    RoleAbility("Add, change and remove owners", least=OWNER),
    RoleAbility("Delete the workspace", least=OWNER),
)

_SUMMARIES = {
    VIEWER: "Sees everything, changes nothing.",
    MEMBER: "Runs checks, adds projects and attaches standards to them.",
    MAINTAINER: "Everything a member can, plus deciding what is enforced: change and detach standards, "
    "remove projects, manage stacks and reports.",
    ADMIN: "Everything a maintainer can, plus running the workspace: connections, AI, settings, API tokens and people.",
    OWNER: "Everything an admin can, plus managing owners and deleting the workspace.",
}


@dataclass(frozen=True)
class RoleGuide:
    """One role, explained."""

    role: str
    label: str
    summary: str
    abilities: tuple[str, ...]

    @classmethod
    def of(cls, role: str) -> RoleGuide:
        return cls(
            role=role,
            label=ROLE_LABELS[role],
            summary=_SUMMARIES[role],
            abilities=tuple(a.text for a in ABILITIES if a.is_given_to(role)),
        )

    @classmethod
    def every(cls) -> tuple[RoleGuide, ...]:
        """From the role that may do least to the one that may do most."""
        return tuple(cls.of(role) for role in reversed(ROLES))
