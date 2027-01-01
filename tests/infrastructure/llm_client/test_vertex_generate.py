from django.test import SimpleTestCase

from sandbox_image.llm_client import LLMClient

from . import test_anthropic_messages, test_gemini_generate
from .conversation import START
from .fake_provider import FakeProvider

PROJECT = "/v1/projects/acme/locations/global"


class VertexGenerateTests(SimpleTestCase):
    def test_gemini_on_vertex(self):
        with FakeProvider(test_gemini_generate.answer([{"text": "fine"}])) as provider:
            reply = LLMClient("vertex_ai/gemini-x", api_key="token", base_url=provider.url + PROJECT).complete(START)
        self.assertEqual(reply.text, "fine")
        self.assertEqual(provider.last["path"], f"{PROJECT}/publishers/google/models/gemini-x:generateContent")
        self.assertEqual(provider.last["headers"]["authorization"], "Bearer token")
        self.assertIn("contents", provider.last["body"])

    def test_claude_on_vertex(self):
        with FakeProvider(test_anthropic_messages.answer([{"type": "text", "text": "fine"}])) as provider:
            reply = LLMClient("vertex_ai/claude-x", api_key="token", base_url=provider.url + PROJECT).complete(START)
        self.assertEqual(reply.text, "fine")
        self.assertEqual(provider.last["path"], f"{PROJECT}/publishers/anthropic/models/claude-x:rawPredict")
        self.assertEqual(provider.last["body"]["anthropic_version"], "vertex-2023-10-16")
        self.assertNotIn("model", provider.last["body"])
