"""What a role is said to do is what it may do."""
from unittest import TestCase

from app.domain.role_guide import ABILITIES, RoleGuide
from app.domain.workspace_permissions import (
    ADMIN,
    MAINTAINER,
    MEMBER,
    OWNER,
    ROLES,
    VIEWER,
    Permission,
    permissions_of,
)


class RoleGuideTests(TestCase):
    def test_every_permission_is_explained_once(self):
        explained = [a.permission for a in ABILITIES if a.permission]
        self.assertCountEqual(explained, list(Permission))

    def test_a_role_is_said_to_do_exactly_what_it_may(self):
        for role in ROLES:
            with self.subTest(role=role):
                said = {a.permission for a in ABILITIES if a.permission and a.is_given_to(role)}
                self.assertEqual(said, permissions_of(role))

    def test_everyone_sees_everything_and_only_owners_delete_the_workspace(self):
        for role in ROLES:
            with self.subTest(role=role):
                abilities = RoleGuide.of(role).abilities
                self.assertIn("See all projects, results and reports", abilities)
                self.assertEqual("Delete the workspace" in abilities, role == OWNER)

    def test_every_role_is_listed_from_least_to_most(self):
        guides = RoleGuide.every()
        self.assertEqual([g.role for g in guides], [VIEWER, MEMBER, MAINTAINER, ADMIN, OWNER])
        sizes = [len(g.abilities) for g in guides]
        self.assertEqual(sizes, sorted(set(sizes)))
