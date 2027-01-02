"""The guided tour on the pages, and the agent page it leads to."""
import json
import re
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.test import TestCase, override_settings
from django.urls import reverse
from model_bakery import baker

from app.domain.models import Membership
from app.domain.tours import SETUP, TEAMMATE
from app.presentation.tours.step_guides import STEP_GUIDES
from app.presentation.tours.tour_spot import ANY_PAGE


class GuidedTourTestCase(TestCase):
    def setUp(self):
        self.tenant = baker.make("app.Tenant", name="Acme")
        self.owner = baker.make("app.Membership", tenant=self.tenant, role="owner")
        self.client.force_login(self.owner.user)

    def on_page(self, url):
        html = self.client.get(url).content.decode()
        found = re.search(r'<script id="guided-tour-data"[^>]*>(.*?)</script>', html, re.S)
        return json.loads(found.group(1)) if found else None


class TestTheTourOnThePage(GuidedTourTestCase):
    def test_starts_on_the_first_visit(self):
        tour = self.on_page("/dashboard/")
        self.assertEqual((tour["step"], tour["number"]), ("menu", 1))
        self.assertEqual(len(tour["spots"]), 1)

    def test_the_menu_is_explained_on_any_page(self):
        self.assertEqual(len(self.on_page("/stacks/")["spots"]), 1)

    def test_another_page_gets_only_the_clicks_that_lead_there(self):
        self.client.post("/tour/move-on/", {"step": "menu"})
        tour = self.on_page("/stacks/")
        self.assertEqual(tour["spots"], [])
        self.assertEqual(tour["way"]["clicks"][-1]["anchor"], "[data-tour-link=marketplace]")

    def test_moving_on_answers_with_the_next_step(self):
        answer = self.client.post("/tour/move-on/", {"step": "menu", "page": "marketplace_browse"}).json()
        self.assertEqual(answer["tour"]["step"], "standards")
        self.assertTrue(answer["tour"]["spots"])
        self.assertEqual(self.client.get("/tour/?page=dashboard").json()["tour"]["step"], "standards")

    def test_ending_it_removes_it_from_every_page(self):
        self.client.post("/tour/end/")
        self.assertIsNone(self.on_page("/dashboard/"))

    def test_taking_it_again_opens_its_first_page(self):
        self.client.post("/tour/end/")
        response = self.client.post("/tour/take/")
        self.assertRedirects(response, "/dashboard/")
        self.assertEqual(self.on_page("/dashboard/")["step"], "menu")

    def test_a_superuser_helping_out_is_not_toured(self):
        helper = baker.make("app.User", is_superuser=True)
        self.client.force_login(helper)
        self.client.post("/tenants/switch/", {"tenant_id": str(self.tenant.pk)})
        self.assertIsNone(self.on_page("/dashboard/"))
        self.assertEqual(self.client.post("/tour/move-on/", {"step": "menu"}).json(), {"tour": None})
        self.assertEqual(Membership.objects.get(pk=self.owner.pk).tour_status, "")

    def test_moving_on_needs_a_post(self):
        self.assertEqual(self.client.get("/tour/move-on/").status_code, 405)


class TestEveryStepHasSomethingToSay(TestCase):
    def test_every_step_is_written_and_its_spots_are_on_real_pages(self):
        from django.urls import get_resolver

        pages = {key for key in get_resolver().reverse_dict if isinstance(key, str)}
        for tour in (SETUP, TEAMMATE):
            self.assertEqual(set(STEP_GUIDES[tour.key]), {step.key for step in tour.steps})
            for guide in STEP_GUIDES[tour.key].values():
                self.assertTrue(guide.spots)
                in_the_top_bar = {spot.page for spot in guide.spots} == {ANY_PAGE}
                self.assertEqual(not guide.way, in_the_top_bar)
                for spot in guide.spots:
                    self.assertIn(spot.page, pages | {ANY_PAGE})

    def test_every_marked_element_is_in_a_template(self):
        templates = "".join(
            path.read_text() for path in (Path(settings.BASE_DIR) / "app/templates").rglob("*.html")
        )
        for guides in STEP_GUIDES.values():
            for guide in guides.values():
                for marked in (*guide.spots, *guide.way):
                    for kind, name in re.findall(r"\[(data-tour(?:-link)?)=([\w-]+)\]", marked.anchor):
                        mark = "label-{{ label.name }}" if name.startswith("label-") else name
                        self.assertIn(f'{kind}="{mark}"', templates)


class TestConnectYourAgent(GuidedTourTestCase):
    @override_settings(SITE_URL="https://app.gitgrit.dev")
    def test_shows_the_three_steps(self):
        html = self.client.get(reverse("connect_agent")).content.decode()
        self.assertIn("https://gitgrit.dev/install.sh | sh", html)
        self.assertIn("gitgrit auth login</pre>", html)
        self.assertIn("gitgrit check --wait --sha", html)
        self.assertNotIn("data-agent-connected", html)

    @override_settings(SITE_URL="https://gitgrit.example.com", AIRGAPPED=True)
    def test_another_instance_is_named_and_nothing_is_downloaded(self):
        html = self.client.get(reverse("connect_agent")).content.decode()
        self.assertIn("gitgrit auth login --host gitgrit.example.com", html)
        self.assertNotIn("install.sh", html)


class TestTheRunbookExample(GuidedTourTestCase):
    def test_fills_in_the_new_standard(self):
        response = self.client.get("/standards/new/?example=runbook")
        self.assertEqual(response.context["form"].instance.name, "Has a runbook")
        self.assertEqual(len(response.context["form"].instance.test_cases), 2)
        self.assertEqual(tuple(response.context["selected_events"]), ("push", "pull_request"))

    def test_is_offered_on_an_empty_new_standard(self):
        offer = 'href="?example=runbook" class="link link-primary"'
        self.assertContains(self.client.get("/standards/new/"), offer)
        self.assertNotContains(self.client.get("/standards/new/?example=runbook"), offer)

    def test_an_unknown_example_is_an_empty_form(self):
        response = self.client.get("/standards/new/?example=nope")
        self.assertEqual(response.context["form"].instance.name, "")

    def test_its_code_gives_the_answers_its_test_cases_expect(self):
        from app.presentation.standard_example import RUNBOOK

        scope = {}
        exec(RUNBOOK.code, scope)  # our own constant
        for case in RUNBOOK.test_cases:
            project = type("Project", (), {"list_files": lambda self, c=case: c["input"]["list_files"]})()
            evidence = mock.Mock()
            self.assertEqual(scope["evaluate"](project, evidence), case["expected"])
            recorded = [call[0] for call in evidence.method_calls]
            self.assertEqual(recorded, ["present" if case["expected"]["passed"] else "absent"])
