"""The pages as each role meets them: what is refused, how, and what is offered."""
import json

from django.test import TestCase
from django.urls import reverse
from model_bakery import baker

from app.domain.models import APIToken, ProjectStandard, Standard

HTMX = {"HX-Request": "true"}


class RoleTestCase(TestCase):
    def setUp(self):
        self.tenant = baker.make("app.Tenant", name="Acme")
        self.project = baker.make("app.Project", tenant=self.tenant, name="Shop")
        self.attached = self._standard("Pinned images")
        self.other = self._standard("License file")
        ProjectStandard.objects.create(project=self.project, standard=self.attached, importance="required")

    def _standard(self, name):
        return baker.make("app.Standard", tenant=self.tenant, name=name, enabled=True, draft=False)

    def sign_in(self, role):
        user = baker.make("app.User")
        baker.make("app.Membership", user=user, tenant=self.tenant, role=role)
        self.client.force_login(user)
        session = self.client.session
        session["active_tenant_id"] = str(self.tenant.pk)
        session.save()
        return user

    def attachments(self):
        return dict(self.project.project_standards.values_list("standard__name", "importance"))


class RefusalTests(RoleTestCase):
    def test_htmx_gets_a_toast_and_the_page_stays(self):
        self.sign_in("member")
        response = self.client.post(reverse("toggle_standard", args=[self.attached.pk]), headers=HTMX)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response["HX-Reswap"], "none")
        self.assertEqual(
            json.loads(response["HX-Trigger"])["toast"]["text"], "You need to be a maintainer to change standards."
        )
        self.attached.refresh_from_db()
        self.assertTrue(self.attached.enabled)

    def test_a_form_goes_back_to_the_page_it_came_from(self):
        self.sign_in("member")
        page = f"http://testserver{reverse('standard_list')}"
        response = self.client.post(
            reverse("delete_standard", args=[self.attached.pk]), headers={"Referer": page}
        )
        self.assertRedirects(response, page, fetch_redirect_response=False)
        self.assertTrue(Standard.objects.filter(pk=self.attached.pk).exists())

    def test_it_never_goes_back_to_another_site(self):
        self.sign_in("member")
        response = self.client.post(
            reverse("delete_standard", args=[self.attached.pk]), headers={"Referer": "https://evil.example/x"}
        )
        self.assertRedirects(response, reverse("dashboard"), fetch_redirect_response=False)

    def test_opening_a_form_you_may_not_use_goes_to_the_dashboard(self):
        self.sign_in("viewer")
        response = self.client.get(reverse("create_standard"))
        self.assertRedirects(response, reverse("dashboard"), fetch_redirect_response=False)


class AttachingStandardsTests(RoleTestCase):
    def save(self, *standards, **fields):
        return self.client.post(
            reverse("project_standards", args=[self.project.pk]), {"standards": [s.pk for s in standards], **fields}
        )

    def test_a_member_adds_and_changes_nothing_attached_already(self):
        self.sign_in("member")
        self.save(
            self.other,
            **{f"importance-{self.attached.pk}": "minor", f"importance-{self.other.pk}": "major"},
        )
        self.assertEqual(self.attachments(), {"Pinned images": "required", "License file": "major"})

    def test_a_maintainer_replaces_the_set(self):
        self.sign_in("maintainer")
        self.save(self.other)
        self.assertEqual(set(self.attachments()), {"License file"})

    def test_a_viewer_reads_the_table_and_saves_nothing(self):
        self.sign_in("viewer")
        url = reverse("project_standards", args=[self.project.pk])
        self.assertNotContains(self.client.get(url, headers=HTMX), ">Save<")
        self.save(self.other)
        self.assertEqual(set(self.attachments()), {"Pinned images"})

    def test_the_rows_someone_cant_change_are_locked(self):
        for role, locked in (("viewer", 2), ("member", 1), ("maintainer", 0)):
            with self.subTest(role=role):
                self.sign_in(role)
                body = self.client.get(
                    reverse("project_standards", args=[self.project.pk]), headers=HTMX
                ).content.decode()
                self.assertEqual(body.count(" data-locked"), locked)


class BulkEditingProjectsTests(RoleTestCase):
    def bulk(self, action, **fields):
        return self.client.post(
            reverse("bulk_edit_projects"), {"action": action, "ids": [self.project.pk], **fields}, headers=HTMX
        )

    def test_a_member_sets_the_lifecycle_but_not_the_stack(self):
        self.sign_in("member")
        stack = baker.make("app.Stack", tenant=self.tenant)
        self.assertEqual(self.bulk("set_lifecycle", value="production").status_code, 200)
        self.assertEqual(self.bulk("add_to_stack", value=stack.pk).status_code, 403)
        self.assertFalse(stack.projects.exists())

    def test_a_member_attaches_but_neither_detaches_nor_changes_importance(self):
        self.sign_in("member")
        self.bulk("attach_standard", value=self.other.pk, importance="minor")
        self.bulk("attach_standard", value=self.attached.pk, importance="minor")
        self.assertEqual(self.attachments(), {"Pinned images": "required", "License file": "minor"})
        self.assertEqual(self.bulk("detach_standard", value=self.attached.pk).status_code, 403)
        self.assertEqual(len(self.attachments()), 2)

    def test_a_viewer_is_refused_even_an_unknown_action(self):
        self.sign_in("viewer")
        for action in ("set_lifecycle", "nonsense"):
            with self.subTest(action=action):
                self.assertEqual(self.bulk(action, value="production").status_code, 403)


class PagesOfferWhatYouMayDoTests(RoleTestCase):
    PAGES = ("dashboard", "project_list", "standard_list", "stack_list", "report_list", "marketplace_browse",
             "tenant_settings")

    def links(self, role, name, *args):
        self.sign_in(role)
        response = self.client.get(reverse(name, args=args))
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    def test_every_page_opens_for_every_role(self):
        for role in ("viewer", "member", "maintainer", "admin", "owner"):
            for name in self.PAGES:
                with self.subTest(role=role, page=name):
                    self.links(role, name)
            for name, pk in (("project_detail", self.project.pk), ("standard_detail", self.attached.pk)):
                with self.subTest(role=role, page=name):
                    self.links(role, name, pk)

    def test_only_those_who_may_see_the_button(self):
        edit = reverse("edit_standard", args=[self.attached.pk])
        add = reverse("add_project_select")
        remove = reverse("delete_project", args=[self.project.pk])
        for role, sees in (("viewer", ()), ("member", (add,)), ("maintainer", (add, edit, remove))):
            body = (
                self.links(role, "project_list")
                + self.links(role, "standard_list")
                + self.links(role, "project_detail", self.project.pk)
            )
            for url in (add, edit, remove):
                with self.subTest(role=role, url=url):
                    self.assertEqual(f'"{url}"' in body, url in sees)


class WorkspaceTokenRoleTests(RoleTestCase):
    def test_a_token_gets_the_role_picked_and_member_by_default(self):
        self.sign_in("admin")
        self.client.post(reverse("create_workspace_token"), {"token_name": "ci"})
        self.client.post(reverse("create_workspace_token"), {"token_name": "sync", "role": "maintainer"})
        self.assertEqual(
            dict(APIToken.objects.values_list("name", "role")), {"ci": "member", "sync": "maintainer"}
        )

    def test_no_token_is_made_an_admin(self):
        self.sign_in("owner")
        self.client.post(reverse("create_workspace_token"), {"token_name": "ci", "role": "admin"})
        self.assertFalse(APIToken.objects.filter(role="admin").exists())
