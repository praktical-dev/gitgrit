"""Recording the guided tours and adding them up (app.application.tours)."""
from datetime import timedelta
from unittest import mock

from django.test import TestCase
from django.utils import timezone
from model_bakery import baker

from app.application.tours import MemberTour, TourOpinion, TourRunRetention, TourStatistics
from app.domain.models import FeedbackReport, Membership, TourRun


class TourStatisticsTestCase(TestCase):
    def setUp(self):
        self.tenant = baker.make("app.Tenant", name="Acme", slug="acme")
        self.owner = self.someone("owner@example.com")

    def someone(self, email):
        user = baker.make("app.User", email=email)
        return baker.make("app.Membership", tenant=self.tenant, role="owner", user=user)

    def tour(self, member=None):
        return MemberTour(Membership.objects.get(pk=(member or self.owner).pk))

    def outcomes(self, run=None):
        run = run or TourRun.objects.get()
        return {step.key: step.outcome for step in run.steps.all()}


class TestRecording(TourStatisticsTestCase):
    def test_nothing_is_recorded_for_someone_who_never_saw_the_tour(self):
        self.assertIsNotNone(self.tour().step)
        self.assertFalse(TourRun.objects.exists())

    def test_time_adds_up_on_a_step(self):
        self.tour().spent("menu", 10)
        self.tour().spent("menu", 5.5)
        step = TourRun.objects.get().steps.get()
        self.assertEqual((step.key, step.seconds, step.outcome), ("menu", 15.5, ""))

    def test_one_stretch_counts_for_half_an_hour_at_most(self):
        self.tour().spent("menu", 10**9)
        self.assertEqual(TourRun.objects.get().steps.get().seconds, 1800)

    def test_what_was_done_read_and_put_off(self):
        self.tour().move_on_from("menu", 4)
        self.tour().spent("standards", 20)
        baker.make("app.Standard", tenant=self.tenant, name="Has a README")
        self.tour().move_on_from("connect", 3)
        self.assertEqual(
            self.outcomes(),
            # A standard of their own, before the tour came to writing one.
            {"menu": "read", "standards": "done", "connect": "put_off", "write": "already_done"},
        )

    def test_ending_closes_the_run_where_it_was(self):
        self.tour().move_on_from("menu")
        ended = self.tour()
        ended.end(7)
        run = TourRun.objects.get()
        self.assertEqual(ended.closed_run, run)
        self.assertEqual((run.result, self.outcomes(run)["standards"]), ("ended", "ended_here"))

    def test_finishing_closes_the_run(self):
        baker.make("app.Project", tenant=self.tenant, name="api", webhook_id="")
        member = self.someone("new@example.com")
        MemberTour.offer_to(member)
        after = self.tour(member)
        while after.step:
            after = self.tour(member).move_on_from(after.step.key, 1)
        self.assertEqual(after.closed_run.result, "finished")

    def test_taking_it_again_is_another_run(self):
        self.tour().move_on_from("menu")
        self.tour().start_again()
        self.tour().spent("menu", 1)
        self.assertEqual(sorted(TourRun.objects.values_list("closed_as", flat=True)), ["", "ended"])

    def test_a_word_after_the_end_or_about_no_step_is_ignored(self):
        self.tour().spent("nonsense", 5)
        self.tour().end()
        self.tour().spent("menu", 5)
        self.assertEqual(TourRun.objects.count(), 1)
        self.assertEqual(TourRun.objects.get().closed_as, "ended")


class TestOpinion(TourStatisticsTestCase):
    def setUp(self):
        super().setUp()
        baker.make("app.User", is_superuser=True, email="boss@example.com")
        ending = self.tour()
        ending.end()
        self.run = ending.closed_run

    def test_a_comment_reaches_the_team_and_is_kept_only_with_the_run(self):
        with mock.patch("app.tasks.send_email.defer") as defer, self.captureOnCommitCallbacks(execute=True):
            TourOpinion.on(self.owner.user, str(self.run.pk)).explain("too_long", " Six steps would do. ")
        self.run.refresh_from_db()
        self.assertEqual((self.run.stop_reason, self.run.comment), ("too_long", "Six steps would do."))
        sent = defer.call_args.kwargs
        self.assertEqual(sent["to"], ["boss@example.com"])
        self.assertEqual(
            sent["context"]["body"], "Guided tour, ended early (Too long): Six steps would do."
        )
        self.assertFalse(FeedbackReport.objects.exists())

    def test_a_choice_alone_sends_nothing(self):
        with mock.patch("app.tasks.send_email.defer") as defer, self.captureOnCommitCallbacks(execute=True):
            TourOpinion.on(self.owner.user, str(self.run.pk)).explain("not_now", "")
        defer.assert_not_called()

    def test_only_once_and_only_on_your_own(self):
        other = baker.make("app.User")
        self.assertIsNone(TourOpinion.on(other, str(self.run.pk)))
        self.assertIsNone(TourOpinion.on(self.owner.user, "nonsense"))
        TourOpinion.on(self.owner.user, str(self.run.pk)).explain("not_now", "")
        self.assertIsNone(TourOpinion.on(self.owner.user, str(self.run.pk)))


class TestTotals(TourStatisticsTestCase):
    def run_of(self, steps, **fields):
        run = baker.make("app.TourRun", tour="setup", **fields)
        for key, (outcome, seconds) in steps.items():
            baker.make("app.TourRunStep", run=run, key=key, outcome=outcome, seconds=seconds)
        return run

    def test_adds_up_the_runs_of_a_tour(self):
        long_ago = timezone.now() - timedelta(days=30)
        self.run_of({"menu": ("read", 10), "standards": ("done", 50)}, closed_as="finished", rating=5)
        self.run_of({"menu": ("read", 30), "standards": ("already_done", 0)}, closed_as="finished", rating=4)
        self.run_of({"menu": ("ended_here", 20)}, closed_as="ended", stop_reason="not_now")
        self.run_of({"menu": ("", 2)}, last_seen_at=long_ago)
        self.run_of({"menu": ("", 2)})

        [setup] = TourStatistics.of_each_tour(TourRun.objects.all())

        self.assertEqual(
            (setup.started, setup.finished, setup.ended, setup.abandoned, setup.in_progress),
            (5, 2, 1, 1, 1),
        )
        self.assertEqual((setup.average_rating, setup.ratings, setup.median_seconds), (4.5, 2, 45))
        self.assertEqual(setup.stop_reasons, [("Not now", 1)])
        menu, standards = setup.steps[:2]
        self.assertEqual((menu.reached, menu.read, menu.ended_here, menu.median_seconds), (5, 2, 1, 10))
        self.assertEqual((standards.reached, standards.done, standards.already_done), (1, 1, 1))


class TestRetention(TourStatisticsTestCase):
    def test_after_a_year_only_the_numbers_stay(self):
        kept = {"user": self.owner.user, "tenant": self.tenant, "comment": "Nice", "rating": 4}
        old = baker.make(
            "app.TourRun", closed_as="finished", started_at=timezone.now() - timedelta(days=366), **kept
        )
        recent = baker.make("app.TourRun", closed_as="finished", **kept)
        self.assertEqual(TourRunRetention.forget_people(), 1)
        old.refresh_from_db()
        recent.refresh_from_db()
        self.assertEqual((old.user, old.tenant, old.comment, old.rating), (None, None, "", 4))
        self.assertEqual(recent.comment, "Nice")

    def test_a_deleted_account_is_forgotten_at_once(self):
        gone = baker.make("app.User")
        run = baker.make("app.TourRun", user=gone, tenant=self.tenant, comment="Nice")
        gone.delete()
        TourRunRetention.forget_people()
        run.refresh_from_db()
        self.assertEqual((run.user, run.tenant, run.comment), (None, None, ""))
