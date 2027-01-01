"""What every provider shares: errors, retries, addresses, the model list."""
from unittest.mock import patch

from django.test import SimpleTestCase

from app.domain.models import LLMProviderType
from sandbox_image.llm_client import PROVIDERS, LLMClient, ModelCatalog, ProviderError

from .conversation import START
from .fake_provider import FakeProvider
from .test_openai_chat import answer

SLEEP = "sandbox_image.llm_client.client.time.sleep"
# Real capture 2026-09-23, Gemini's free tier.
GEMINI_BUSY = {
    "error": {
        "code": 429,
        "message": "You exceeded your current quota ... limit: 15, model: x\nPlease retry in 47.540714403s.",
        "status": "RESOURCE_EXHAUSTED",
    }
}


def client(provider, kind="openai", key="k"):
    return LLMClient(f"{kind}/x", api_key=key, base_url=provider.url)


class ProviderTableTests(SimpleTestCase):
    def test_every_provider_a_workspace_can_pick_is_supported(self):
        self.assertEqual(set(PROVIDERS), set(LLMProviderType.values))

    def test_an_unknown_model_is_refused(self):
        for model in ("x", "nobody/x", "openai/"):
            with self.subTest(model), self.assertRaises(ValueError):
                LLMClient(model)

    def test_the_address_is_checked(self):
        with self.assertRaisesRegex(ValueError, "needs a base URL"):
            LLMClient("azure/x", api_key="k")
        with self.assertRaisesRegex(ValueError, "https://"):
            LLMClient("openai/x", api_key="k", base_url="file:///etc/passwd")


class ErrorTests(SimpleTestCase):
    def test_a_refusal_says_what_the_provider_said_without_the_key(self):
        body = {"error": {"message": "Incorrect API key provided: sk-secret.", "type": "invalid_request_error"}}
        with FakeProvider((401, body, {})) as provider, self.assertRaises(ProviderError) as caught:
            client(provider, key="sk-secret").complete(START)
        self.assertEqual(caught.exception.status_code, 401)
        self.assertEqual(
            str(caught.exception),
            "AI provider openai refused the request (HTTP 401): Incorrect API key provided: ***.",
        )
        self.assertNotIn("sk-secret", caught.exception.body)

    def test_a_key_http_cannot_carry_is_not_quoted(self):
        with FakeProvider() as provider, self.assertRaises(ProviderError) as caught:
            client(provider, key="sk-one\nsk-two").complete(START)
        self.assertNotIn("sk-", str(caught.exception))

    def test_a_redirect_is_not_followed(self):
        with FakeProvider() as elsewhere, FakeProvider((307, "", {"location": elsewhere.url})) as provider:
            with self.assertRaises(ProviderError) as caught:
                client(provider).complete(START)
        self.assertEqual(caught.exception.status_code, 307)
        self.assertEqual(elsewhere.requests, [])

    def test_it_does_not_call_itself_urllib(self):
        """Groq's Cloudflare answers Python's own User-Agent with a 403
        (error code 1010), seen 2027-01-01."""
        with FakeProvider(answer("ok")) as provider:
            client(provider).complete(START)
        self.assertEqual(provider.last["headers"]["user-agent"], "GitGrit")

    def test_no_answer_and_an_answer_that_is_not_json(self):
        with FakeProvider((200, "<html>", {})) as provider:
            with self.assertRaisesRegex(ProviderError, "not JSON"):
                client(provider).complete(START)
        with self.assertRaisesRegex(ProviderError, "did not answer: could not connect") as caught:
            client(provider).complete(START)
        self.assertIsNone(caught.exception.status_code)


class RetryTests(SimpleTestCase):
    def test_a_rate_limit_waits_as_long_as_the_provider_says(self):
        heard = []
        with FakeProvider((429, GEMINI_BUSY, {}), (429, {}, {"retry-after": "7"}), answer("ok")) as provider:
            with patch(SLEEP) as sleep:
                reply = client(provider).complete(START, on_retry=heard.append)
        self.assertEqual(reply.text, "ok")
        waits = [c.args[0] for c in sleep.call_args_list]
        self.assertAlmostEqual(waits[0], 48.54, places=1)
        self.assertEqual(waits[1], 8)
        self.assertIn("rate limit", heard[0])
        self.assertIn("attempt 1/3", heard[0])

    def test_waits_are_capped_and_retries_end(self):
        with FakeProvider(*[(429, {}, {"retry-after": "300"})] * 4) as provider, patch(SLEEP) as sleep:
            with self.assertRaises(ProviderError) as caught:
                client(provider).complete(START)
        self.assertEqual([c.args[0] for c in sleep.call_args_list], [65, 65, 65])
        self.assertEqual(caught.exception.status_code, 429)

    def test_an_outage_is_retried(self):
        with FakeProvider((529, {}, {}), (503, "busy", {}), answer("ok")) as provider, patch(SLEEP):
            self.assertEqual(client(provider).complete(START).text, "ok")

    def test_what_waiting_cannot_fix_is_not_retried(self):
        empty = {"error": {"message": "You exceeded your current quota", "code": "insufficient_quota"}}
        gated = {"error": {"code": 429, "details": [{"quotaValue": "0"}]}}
        for status, body in ((400, {}), (403, {}), (429, empty), (429, gated)):
            with self.subTest(body=body), FakeProvider((status, body, {})) as provider, patch(SLEEP) as sleep:
                with self.assertRaises(ProviderError) as caught:
                    client(provider).complete(START)
                sleep.assert_not_called()
                self.assertEqual("out of quota" in str(caught.exception), status == 429)


class ModelCatalogTests(SimpleTestCase):
    def names(self, kind, listing):
        with FakeProvider(listing) as provider:
            found = ModelCatalog(kind, api_key="k", base_url=provider.url).names(timeout=5)
        return found, provider.last

    def test_openai_style(self):
        found, request = self.names("mistral", {"data": [{"id": "a"}, {}]})
        self.assertEqual((found, request["path"]), (["a"], "/v1/models"))
        self.assertEqual(request["headers"]["authorization"], "Bearer k")

    def test_openrouter_is_asked_for_the_list_that_checks_the_key(self):
        self.assertEqual(self.names("openrouter", {"data": []})[1]["path"], "/models/user")

    def test_anthropic(self):
        found, request = self.names("anthropic", {"data": [{"id": "claude-x"}]})
        self.assertEqual((found, request["path"]), (["claude-x"], "/v1/models"))
        self.assertEqual(request["headers"]["x-api-key"], "k")

    def test_gemini_keeps_chat_models(self):
        found, request = self.names("gemini", {"models": [
            {"name": "models/gemini-x", "supportedGenerationMethods": ["generateContent"]},
            {"name": "models/embed", "supportedGenerationMethods": ["embedContent"]},
            {"name": "models/old"},
        ]})
        self.assertEqual((found, request["path"]), (["gemini-x", "old"], "/models"))

    def test_bedrock_and_vertex_have_no_list_a_key_can_read(self):
        for kind in ("bedrock", "vertex_ai"):
            self.assertEqual(ModelCatalog(kind, api_key="k").names(timeout=5), [])
