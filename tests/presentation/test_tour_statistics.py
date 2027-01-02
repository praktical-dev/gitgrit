"""Telling the server how a tour goes, and the admin's Guided tour section."""
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from model_bakery import baker

from app.domain.models import TourRun


class TestTellingHowItGoes(TestCase):
    def setUp(self):
        self.tenant = baker.make("app.Tenant", name="Acme")
        self.owner = baker.make("app.Membership", tenant=self.tenant, role="owner")
        self.client.force_login(self.owner.user)

    def test_time_on_a_step(self):
        for seconds in ("12.5", "nan", "inf", "-3", "soon", ""):
            response = self.client.post("/tour/time/", {"step": "menu", "seconds": seconds})
            self.assertEqual(response.status_code, 204, seconds)
        self.assertEqual(TourRun.objects.get().steps.get().seconds, 12.5)

    def test_ending_asks_why_and_takes_the_answer(self):
        ask = self.client.post("/tour/end/", {"seconds": "3"}).json()["ask"]
        self.assertEqual(ask["reasons"][0], {"value": "knows_it", "label": "I know my way around"})
        self.client.post("/tour/why/", {"run": ask["run"], "reason": "too_long", "comment": ""})
        self.assertEqual(TourRun.objects.get().stop_reason, "too_long")

    def test_the_last_step_takes_a_rating(self):
        baker.make("app.Project", tenant=self.tenant, name="api", webhook_id="")
        self.client.post("/tour/take/")
        self.owner.refresh_from_db()
        self.assertEqual(self.owner.tour, "teammate")
        for step in ("menu", "dashboard", "projects", "result", "library", "reports", "agent"):
            self.client.post("/tour/move-on/", {"step": step, "rating": "1"})
        self.client.post("/tour/move-on/", {"step": "finish", "rating": "4", "comment": ""})
        run = TourRun.objects.get()
        self.assertEqual((run.closed_as, run.rating), ("finished", 4))

    def test_someone_without_a_tour_has_nothing_to_end(self):
        self.client.post("/tour/end/")
        self.assertEqual(self.client.post("/tour/end/").json(), {"tour": None})


class TestAdminSection(TestCase):
    url = reverse("admin_tours")

    def setUp(self):
        self.client.force_login(baker.make("app.User", is_superuser=True, is_staff=True))

    def test_superusers_only(self):
        self.client.force_login(baker.make("app.User"))
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_the_dashboard_has_the_section(self):
        html = self.client.get(reverse("admin_dashboard")).content.decode()
        self.assertIn('href="#section-tours"', html)
        self.assertIn(f'hx-get="{self.url}"', html)

    def test_nobody_yet(self):
        self.assertContains(self.client.get(self.url), "Nobody took a tour in this period.")

    def test_every_tour_then_the_totals(self):
        run = baker.make(
            "app.TourRun", tour="setup", closed_as="ended", user__email="ada@example.com",
            tenant__name="Acme", stop_reason="too_long", comment="<b>Six</b> steps",
        )
        baker.make("app.TourRunStep", run=run, key="connect", outcome="ended_here", seconds=75)
        html = self.client.get(self.url).content.decode()
        for text in ("ada@example.com", "Acme", "Connect GitHub or GitLab", "1 min 15 s", "Too long",
                     "&lt;b&gt;Six&lt;/b&gt; steps"):
            self.assertIn(text, html)
        self.assertLess(html.index("data-tour-runs"), html.index('data-tour-totals="setup"'))

    def test_a_person_no_longer_kept(self):
        baker.make("app.TourRun", tour="teammate", closed_as="finished", rating=5)
        self.assertContains(self.client.get(self.url), "No longer kept")

    def test_the_number_of_queries_does_not_grow_with_the_tours(self):
        def queries():
            with CaptureQueriesContext(connection) as seen:
                self.client.get(self.url)
            return len(seen)

        baker.make("app.TourRunStep", run__tour="setup", key="menu")
        few = queries()
        for _ in range(5):
            baker.make("app.TourRunStep", run__tour="setup", key="menu")
        self.assertEqual(queries(), few)
