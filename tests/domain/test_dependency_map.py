"""The dependency map's guessing rules (``app.domain.dependency_map``)."""
from django.test import SimpleTestCase

from app.domain.dependency_map import (
    DEFAULT_SCHEDULE,
    GuessNeed,
    InvalidMapSetting,
    MapGuessingOff,
    MapModelChoice,
    MapSchedulePreset,
)

A = "a" * 40
B = "b" * 40


class GuessNeedTests(SimpleTestCase):
    def test_an_unchanged_default_branch_is_not_guessed(self):
        need = GuessNeed.of(A, A, last_ok=True)
        self.assertFalse(need.guess)
        self.assertEqual(need.reason, "unchanged since aaaaaaa")

    def test_a_new_commit_is_guessed(self):
        need = GuessNeed.of(B, A, last_ok=True)
        self.assertTrue(need.guess)
        self.assertIn("aaaaaaa to bbbbbbb", need.reason)

    def test_a_project_never_guessed_is_guessed(self):
        self.assertTrue(GuessNeed.of(A, "", last_ok=True).guess)

    def test_a_failed_last_guess_is_guessed_again_on_the_same_commit(self):
        self.assertTrue(GuessNeed.of(A, A, last_ok=False).guess)

    def test_an_unknown_head_is_not_guessed(self):
        self.assertFalse(GuessNeed.of("", "", last_ok=True).guess)
        self.assertFalse(GuessNeed.of("", A, last_ok=False).guess)

    def test_guess_now_ignores_the_change_check(self):
        self.assertTrue(GuessNeed.of(A, A, last_ok=True, forced=True).guess)
        self.assertTrue(GuessNeed.of("", A, last_ok=True, forced=True).guess)


class MapGuessingOffTests(SimpleTestCase):
    def test_off_refuses_and_on_lets_through(self):
        with self.assertRaises(MapGuessingOff):
            MapGuessingOff.check(False)
        MapGuessingOff.check(True)


class MapModelChoiceTests(SimpleTestCase):
    def test_the_default_is_the_reasoning_role(self):
        self.assertEqual(MapModelChoice.default().key, "role:reasoning")

    def test_keys_round_trip(self):
        for key in ("role:code", "model:p-1:claude-haiku", "model:p-1:ollama:llama3"):
            self.assertEqual(MapModelChoice.of_key(key).key, key)
        self.assertEqual(MapModelChoice.of_key("model:p-1:ollama:llama3").model, "ollama:llama3")

    def test_an_unknown_role_or_a_half_model_is_refused(self):
        for key in ("role:poetry", "model:p-1:", "model::m", "nonsense", ""):
            with self.assertRaises(InvalidMapSetting, msg=key):
                MapModelChoice.of_key(key)

    def test_a_role_and_a_model_together_are_refused(self):
        with self.assertRaises(InvalidMapSetting):
            MapModelChoice(role="code", provider_id="p", model="m")


class MapSchedulePresetTests(SimpleTestCase):
    def test_daily_at_three_is_the_default_and_a_preset(self):
        self.assertEqual(DEFAULT_SCHEDULE, "0 3 * * *")
        self.assertEqual(MapSchedulePreset.of_cron(" 0  3 * * * ").name, "daily")

    def test_presets_by_name_and_a_custom_cron_is_none(self):
        self.assertEqual(MapSchedulePreset.named("hourly").cron, "0 * * * *")
        self.assertEqual(MapSchedulePreset.named("weekly").cron, "0 3 * * 1")
        self.assertIsNone(MapSchedulePreset.of_cron("15 4 * * *"))
        self.assertIsNone(MapSchedulePreset.named("fortnightly"))
