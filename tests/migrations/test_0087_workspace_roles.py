"""Members become maintainers, so nobody loses what they could do."""
import importlib

from django.apps import apps
from django.test import TestCase
from model_bakery import baker

from app.domain.models import APIToken, Membership

migration = importlib.import_module("app.migrations.0087_workspace_roles")


class WorkspaceRolesMigrationTests(TestCase):
    def setUp(self):
        self.tenant = baker.make("app.Tenant")
        for role in ("owner", "admin", "member"):
            baker.make("app.Membership", tenant=self.tenant, role=role)

    def roles(self):
        return sorted(Membership.objects.filter(tenant=self.tenant).values_list("role", flat=True))

    def test_members_become_maintainers_and_nobody_else_changes(self):
        migration.members_become_maintainers(apps, None)
        self.assertEqual(self.roles(), ["admin", "maintainer", "owner"])

    def test_going_back_leaves_only_the_three_old_roles(self):
        migration.members_become_maintainers(apps, None)
        baker.make("app.Membership", tenant=self.tenant, role="viewer")
        migration.back_to_three_roles(apps, None)
        self.assertEqual(self.roles(), ["admin", "member", "member", "owner"])

    def test_tokens_from_before_keep_writing(self):
        """Existing rows take the database default; new tokens are members."""
        field = APIToken._meta.get_field("role")
        self.assertEqual(field.db_default, "maintainer")
        self.assertEqual(field.default, "member")
