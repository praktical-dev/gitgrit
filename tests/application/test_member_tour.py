"""Taking a member through their tour (app.application.tours)."""
from unittest import mock

from django.test import TestCase
from model_bakery import baker

from app.application.cli_sign_in import CLI_CLIENT_ID
from app.application.membership_service import add_member
from app.application.tours import MemberTour
from app.domain.models import Membership


class MemberTourTestCase(TestCase):
    def setUp(self):
        self.tenant = baker.make("app.Tenant", name="Acme")
        self.owner = baker.make("app.Membership", tenant=self.tenant, role="owner")

    def tour(self, membership=None):
        return MemberTour(Membership.objects.get(pk=(membership or self.owner).pk))

    def step(self, membership=None):
        step = self.tour(membership).step
        return step.key if step else None

    def add_project(self):
        return baker.make("app.Project", tenant=self.tenant, name="api", webhook_id="")


class TestWhoGetsATour(MemberTourTestCase):
    def test_the_owner_of_an_empty_workspace_sets_it_up(self):
        self.assertEqual(self.tour().tour.key, "setup")
        self.assertEqual(self.step(), "menu")

    def test_members_from_before_tours_get_none(self):
        member = baker.make("app.Membership", tenant=self.tenant, role="member")
        self.add_project()
        self.assertIsNone(self.step())
        self.assertIsNone(self.step(member))

    def test_someone_who_joins_a_working_team_gets_the_teammate_tour(self):
        self.add_project()
        with mock.patch("app.tasks.send_email.defer"):
            joined = add_member(self.tenant, baker.make("app.User"), "member", by=self.owner.user)
        self.assertEqual(self.tour(joined).tour.key, "teammate")

    def test_an_admin_who_joins_an_empty_workspace_helps_to_set_it_up(self):
        with mock.patch("app.tasks.send_email.defer"):
            joined = add_member(self.tenant, baker.make("app.User"), "admin", by=self.owner.user)
        self.assertEqual(self.tour(joined).tour.key, "setup")


class TestMovingOn(MemberTourTestCase):
    def test_what_is_done_in_the_workspace_moves_the_tour(self):
        self.tour().move_on_from("menu")
        self.assertEqual(self.step(), "standards")
        installed = baker.make("app.Standard", tenant=self.tenant, source_version=1)
        self.assertEqual(self.step(), "connect")
        baker.make("app.PlatformConnection", tenant=self.tenant)
        self.assertEqual(self.step(), "project")
        project = self.add_project()
        self.assertEqual(self.step(), "result")
        self.tour().move_on_from("result")
        baker.make("app.ProjectStandard", project=project, standard=installed)
        self.assertEqual(self.step(), "write")
        own = baker.make("app.Standard", tenant=self.tenant)
        self.assertEqual(self.step(), "attach")
        baker.make("app.ProjectStandard", project=project, standard=own)
        self.assertEqual(self.step(), "report")
        baker.make("app.Report", tenant=self.tenant)
        self.assertEqual(self.step(), "agent")
        self.sign_in_cli(self.owner.user)
        self.assertEqual(self.step(), "dashboard")
        self.tour().move_on_from("dashboard")
        self.assertEqual(self.step(), "finish")
        self.tour().move_on_from("finish")
        self.owner.refresh_from_db()
        self.assertEqual(self.owner.tour_status, "finished")
        self.assertIsNone(self.step())

    def sign_in_cli(self, user):
        from oauth2_provider.models import get_application_model, get_refresh_token_model

        application = get_application_model().objects.get(client_id=CLI_CLIENT_ID)
        get_refresh_token_model().objects.create(user=user, application=application, token="t")

    def test_another_workspaces_things_do_not_count(self):
        self.tour().move_on_from("menu")
        baker.make("app.Standard", tenant=baker.make("app.Tenant"))
        self.assertEqual(self.step(), "standards")

    def test_an_unknown_step_changes_nothing(self):
        self.tour().move_on_from("nonsense")
        self.owner.refresh_from_db()
        self.assertEqual((self.owner.tour_status, self.owner.tour_passed), ("", []))


class TestEndingAndStartingAgain(MemberTourTestCase):
    def test_an_ended_tour_stays_ended(self):
        self.tour().end()
        self.assertIsNone(self.step())

    def test_starting_again_goes_back_to_the_first_step(self):
        self.tour().move_on_from("menu")
        self.tour().end()
        self.assertEqual(self.tour().start_again().step.key, "menu")

    def test_an_unfinished_setup_is_picked_up_as_the_setup_tour(self):
        self.tour().end()
        self.add_project()
        self.assertEqual(self.tour().start_again().tour.key, "setup")
