"""What each role may do, without a database."""
from unittest import TestCase

from app.domain.workspace_permissions import (
    ADMIN,
    MAINTAINER,
    MEMBER,
    OWNER,
    ROLES,
    TOKEN_ROLES,
    VIEWER,
    Permission,
    lowest_role_for,
    permissions_of,
    refusal,
)
from app.domain.workspace_roles import Actor

EVERYTHING = frozenset(Permission)
MANAGES_THE_WORKSPACE = {
    Permission.MANAGE_CONNECTIONS,
    Permission.MANAGE_AI,
    Permission.MANAGE_SETTINGS,
    Permission.MANAGE_TOKENS,
    Permission.MANAGE_PEOPLE,
}


class RoleTests(TestCase):
    def test_a_viewer_changes_nothing(self):
        self.assertEqual(permissions_of(VIEWER), frozenset())

    def test_a_member_brings_projects_in_and_runs_checks(self):
        self.assertEqual(
            permissions_of(MEMBER),
            {Permission.RUN_CHECKS, Permission.SET_UP_PROJECTS, Permission.ATTACH_STANDARDS},
        )

    def test_a_maintainer_does_everything_but_manage_the_workspace(self):
        self.assertEqual(permissions_of(MAINTAINER), EVERYTHING - MANAGES_THE_WORKSPACE)

    def test_owners_and_admins_do_everything(self):
        for role in (OWNER, ADMIN):
            with self.subTest(role=role):
                self.assertEqual(permissions_of(role), EVERYTHING)

    def test_each_role_does_all_the_next_one_may(self):
        for higher, lower in zip(ROLES, ROLES[1:]):
            with self.subTest(higher=higher, lower=lower):
                self.assertLessEqual(permissions_of(lower), permissions_of(higher))

    def test_no_role_and_an_unknown_role_may_do_nothing(self):
        for role in (None, "", "boss"):
            with self.subTest(role=role):
                self.assertEqual(permissions_of(role), frozenset())

    def test_no_token_can_manage_the_workspace(self):
        for role in TOKEN_ROLES:
            with self.subTest(role=role):
                self.assertFalse(permissions_of(role) & MANAGES_THE_WORKSPACE)


class ActorTests(TestCase):
    def test_a_superuser_acts_as_an_owner_whatever_their_role(self):
        self.assertTrue(Actor("root", role=VIEWER, is_superuser=True).can(Permission.MANAGE_PEOPLE))
        self.assertTrue(Actor("root", is_superuser=True).can(Permission.MANAGE_PEOPLE))

    def test_someone_outside_the_workspace_may_do_nothing(self):
        self.assertFalse(any(Actor("zoe").can(p) for p in Permission))


class RefusalTests(TestCase):
    def test_it_names_the_least_role_that_would_do(self):
        self.assertEqual(lowest_role_for(Permission.RUN_CHECKS), MEMBER)
        self.assertEqual(refusal(Permission.MANAGE_STANDARDS), "You need to be a maintainer to change standards.")
        self.assertEqual(refusal(Permission.MANAGE_AI), "You need to be an admin to manage AI settings.")
