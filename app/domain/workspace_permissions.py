"""What each workspace role may do. Pure Python (no Django).

The rules:
- Every role sees everything in the workspace; permissions are for changes.
- A viewer changes nothing.
- A member brings projects in and runs checks: adds and sets up projects,
  attaches standards to them, runs them.
- A maintainer also decides what is enforced: writes, turns off and deletes
  standards, takes them off projects, changes how much an attached one
  matters and when it runs, deletes projects, and manages stacks and reports.
- Owners and admins also manage the workspace itself: connections, AI,
  settings, workspace tokens and people.
- What only owners do (owners themselves, deleting the workspace) is a rule
  about people, so it is in ``app.domain.workspace_roles``.
- A workspace token has a role too, never above maintainer: managing the
  workspace takes a person.
"""

from __future__ import annotations

from enum import StrEnum


class Permission(StrEnum):
    """One kind of change, named for what it lets someone do. The value
    completes "You need the ... role to ..."."""

    RUN_CHECKS = "run checks"
    SET_UP_PROJECTS = "add or set up projects"
    ATTACH_STANDARDS = "attach standards"

    MANAGE_STANDARDS = "change standards"
    MANAGE_ATTACHMENTS = "detach standards or change how they apply"
    DELETE_PROJECTS = "delete projects"
    MANAGE_STACKS = "change stacks"
    MANAGE_REPORTS = "change reports"

    MANAGE_CONNECTIONS = "manage connections"
    MANAGE_AI = "manage AI settings"
    MANAGE_SETTINGS = "manage workspace settings"
    MANAGE_TOKENS = "manage workspace tokens"
    MANAGE_PEOPLE = "manage people"


OWNER = "owner"
ADMIN = "admin"
MAINTAINER = "maintainer"
MEMBER = "member"
VIEWER = "viewer"

# From most to least: each role may do everything the next one may.
ROLES = (OWNER, ADMIN, MAINTAINER, MEMBER, VIEWER)
ROLE_LABELS = {
    OWNER: "Owner",
    ADMIN: "Admin",
    MAINTAINER: "Maintainer",
    MEMBER: "Member",
    VIEWER: "Viewer",
}
# The roles a workspace token can have.
TOKEN_ROLES = (MAINTAINER, MEMBER, VIEWER)

_ADDED_BY_ROLE = {
    VIEWER: frozenset(),
    MEMBER: frozenset(
        {Permission.RUN_CHECKS, Permission.SET_UP_PROJECTS, Permission.ATTACH_STANDARDS}
    ),
    MAINTAINER: frozenset(
        {
            Permission.MANAGE_STANDARDS,
            Permission.MANAGE_ATTACHMENTS,
            Permission.DELETE_PROJECTS,
            Permission.MANAGE_STACKS,
            Permission.MANAGE_REPORTS,
        }
    ),
    ADMIN: frozenset(
        {
            Permission.MANAGE_CONNECTIONS,
            Permission.MANAGE_AI,
            Permission.MANAGE_SETTINGS,
            Permission.MANAGE_TOKENS,
            Permission.MANAGE_PEOPLE,
        }
    ),
    OWNER: frozenset(),
}


def permissions_of(role: str | None) -> frozenset[Permission]:
    """Everything ``role`` may do; nothing for no role or an unknown one."""
    if role not in ROLES:
        return frozenset()
    granted = ROLES[ROLES.index(role):]
    return frozenset().union(*(_ADDED_BY_ROLE[r] for r in granted))


def lowest_role_for(permission: Permission) -> str:
    """The least a person must be to have ``permission``."""
    return next(r for r in reversed(ROLES) if permission in permissions_of(r))


def refusal(permission: Permission) -> str:
    """Why someone without ``permission`` is refused, for people."""
    label = ROLE_LABELS[lowest_role_for(permission)].lower()
    article = "an" if label[0] in "aeiou" else "a"
    return f"You need to be {article} {label} to {permission}."
