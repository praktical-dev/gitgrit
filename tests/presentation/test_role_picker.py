"""Whoever picks a role sees what it lets someone do."""
import re

from django.test import TestCase
from django.urls import reverse
from model_bakery import baker

from app.domain.role_guide import ABILITIES, RoleGuide


class RolePickerTests(TestCase):
    def page(self, role):
        tenant = baker.make("app.Tenant")
        user = baker.make("app.User")
        baker.make("app.Membership", user=user, tenant=tenant, role=role)
        baker.make("app.Membership", user__email="mia@example.com", tenant=tenant, role="member")
        self.client.force_login(user)
        session = self.client.session
        session["active_tenant_id"] = str(tenant.pk)
        session.save()
        return self.client.get(reverse("tenant_settings")).content.decode()

    def options(self, html, label):
        picker = html.split(f'data-label="{label}"', 1)[1].split("data-compare-roles", 1)[0]
        return re.findall(r'data-role-option="(\w+)"', picker), picker

    def test_each_role_offered_says_what_it_does(self):
        roles, picker = self.options(self.page("owner"), "Role of mia@example.com")
        self.assertEqual(roles, ["viewer", "member", "maintainer", "admin", "owner"])
        for role in roles:
            with self.subTest(role=role):
                self.assertIn(RoleGuide.of(role).summary, picker)
        self.assertEqual(picker.count('aria-checked="true"'), 1)

    def test_an_admin_is_not_offered_owner_and_a_token_stops_at_maintainer(self):
        html = self.page("admin")
        self.assertEqual(self.options(html, "Role of mia@example.com")[0][-1], "admin")
        self.assertEqual(html.count('data-role-option="owner"'), 0)
        token = html.split('name="token_name"', 1)[1]
        self.assertEqual(self.options(token, "Role")[0], ["viewer", "member", "maintainer"])

    def test_everyone_can_compare_the_roles(self):
        html = self.page("viewer")
        self.assertIn("data-compare-roles", html)
        self.assertEqual(html.count('id="roles-dialog"'), 1)
        for ability in ABILITIES:
            self.assertIn(ability.text, html)
