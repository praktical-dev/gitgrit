"""Model discovery: the catalog, the access probe, and what the page is told."""
import io
import os
import threading
from unittest.mock import patch

from django.core.management import call_command
from django.test import SimpleTestCase

from app.infrastructure.llm_models import Discovery, ProbeResult, _probe_model, discover, probe_models
from app.infrastructure.llm_models import test_provider as check_provider

from .llm_client import test_gemini_generate
from .llm_client.fake_provider import FakeProvider

PROBE = "app.infrastructure.llm_models._probe_model"


def _verdicts(mapping):
    """Fake probe: model -> True/False/None."""
    return lambda pt, b, k, m, t: ProbeResult(m, mapping[m], 200 if mapping[m] else 400, "x")


class ProbeTests(SimpleTestCase):
    def probe(self, answer, kind="gemini"):
        with FakeProvider(answer) as provider:
            result = _probe_model(kind, provider.url, "k", "m", 8.0)
        self.request = provider.last
        return result

    def test_it_makes_one_tiny_call(self):
        result = self.probe(test_gemini_generate.answer([{"text": "h"}], "MAX_TOKENS"))
        self.assertEqual(result, ProbeResult("m", True, 200))
        self.assertEqual(self.request["body"]["generationConfig"], {"maxOutputTokens": 1})

    def test_only_a_definite_refusal_rejects_a_model(self):
        for status, verdict in {400: False, 401: False, 402: False, 403: False, 404: False, 500: None, 503: None}.items():
            with self.subTest(status):
                result = self.probe((status, {"error": {"message": "why"}}, {}))
                self.assertEqual(result, ProbeResult("m", verdict, status, "why"))
        self.assertIsNone(_probe_model("gemini", "http://127.0.0.1:1", "k", "m", 1.0).verdict)

    def test_a_429_with_no_quota_is_no_access_but_a_busy_one_is_access(self):
        gated = {"error": {"code": 429, "details": [{"violations": [{"quotaValue": "0"}]}]}}
        busy = {"error": {"code": 429, "details": [{"violations": [{"quotaValue": "10"}]}]}}
        self.assertIs(self.probe((429, gated, {})).verdict, False)
        self.assertIs(self.probe((429, busy, {})).verdict, True)

    def test_a_model_that_thinks_past_the_one_token_is_usable(self):
        body = {"error": {"message": "Could not finish the message because max_tokens or model output limit was reached."}}
        self.assertIs(self.probe((400, body, {}), kind="openai").verdict, True)

    def test_results_keep_the_order_and_unanswered_models_are_kept(self):
        release = threading.Event()

        def slow(pt, b, k, m, t):
            if m == "slow":
                release.wait(2)
                return ProbeResult(m, False, 404)
            return ProbeResult(m, True, 200)

        with patch(PROBE, side_effect=slow):
            results = probe_models("gemini", "", "k", ["slow", "fast"], budget=0.2)
        release.set()
        self.assertEqual([(r.model, r.verdict) for r in results], [("slow", None), ("fast", True)])
        self.assertIn("budget", results[0].detail)
        self.assertEqual(probe_models("gemini", "", "k", []), [])


class DiscoverTests(SimpleTestCase):
    LISTING = {"data": [{"id": "a"}, {"id": "b"}, {"id": "c"}]}

    def test_models_the_key_is_refused_are_dropped(self):
        with FakeProvider(self.LISTING) as provider, patch(
            PROBE, side_effect=_verdicts({"a": True, "b": False, "c": None})
        ):
            found = discover("openai", provider.url, "k")
        self.assertEqual(found.models, ["a", "c"])
        self.assertEqual([r.model for r in found.results], ["a", "b", "c"])

    def test_openrouter_is_not_asked_about_hundreds_of_models(self):
        with FakeProvider(self.LISTING) as provider, patch(PROBE) as probe:
            self.assertEqual(discover("openrouter", provider.url, "k").models, ["a", "b", "c"])
        probe.assert_not_called()

    def test_a_provider_that_is_down_finds_nothing(self):
        self.assertEqual(discover("openai", "http://127.0.0.1:1", "k"), Discovery([], []))
        self.assertFalse(check_provider("openai", "http://127.0.0.1:1", "k"))

    def test_checking_a_provider_reads_its_list(self):
        with FakeProvider(self.LISTING, (401, {}, {})) as provider:
            self.assertTrue(check_provider("openai", provider.url, "k"))
            self.assertFalse(check_provider("openai", provider.url, "k"))

    def test_the_reason_is_the_most_common_refusal(self):
        # Real captures 2026-09-23.
        depleted = "Your prepayment credits are depleted. Please go to AI Studio to manage your project and billing."
        retired = "This model models/gemini-2.5-flash is no longer available to new users. Please update your code."
        results = [
            ProbeResult("a", False, 404, retired),
            ProbeResult("b", False, 402, depleted),
            ProbeResult("c", False, 402, depleted),
            ProbeResult("d", None, 500, "boom"),
        ]
        self.assertEqual(Discovery([], results).reason, "Your prepayment credits are depleted")
        # No reason when something is usable, or when nothing was rejected.
        self.assertEqual(Discovery(["b"], results).reason, "")
        self.assertEqual(Discovery([], results[3:]).reason, "")
        self.assertEqual(Discovery([], []).reason, "")


class ProbeCommandTests(SimpleTestCase):
    def test_it_prints_one_line_per_model(self):
        out = io.StringIO()
        command = "app.management.commands.probe_llm_models"
        results = [ProbeResult("a", True, 200), ProbeResult("b", False, 429, "limit: 0")]
        with patch.dict(os.environ, {"TEST_LLM_KEY": "k"}), patch(
            f"{command}.fetch_catalog", return_value=["a", "b"]
        ), patch(f"{command}.probe_models", return_value=results), patch("sys.stdout", out):
            call_command("probe_llm_models", "gemini", "--api-key-env", "TEST_LLM_KEY", stdout=out)
        for line in ("catalog: 2 models", "usable    200  a", "rejected  429  b  limit: 0",
                     "1 usable, 1 rejected, 0 unknown"):
            self.assertIn(line, out.getvalue())
