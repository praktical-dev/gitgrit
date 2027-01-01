"""What is marked for a provider's cache, and how cached tokens are read."""
from django.test import SimpleTestCase

from sandbox_image.llm_client import LLMClient

from . import test_anthropic_messages, test_bedrock_converse, test_gemini_generate, test_openai_chat
from .conversation import START, TOOLS
from .fake_provider import FakeProvider

CLAUDE = test_anthropic_messages.answer(
    [{"type": "text", "text": "ok"}], cache_read_input_tokens=900, cache_creation_input_tokens=200
)
BEDROCK = test_bedrock_converse.answer([{"text": "ok"}])
GEMINI = test_gemini_generate.answer([{"text": "ok"}])
GEMINI["usageMetadata"]["cachedContentTokenCount"] = 15
OPENAI = test_openai_chat.answer("ok")
OPENAI["usage"]["prompt_tokens_details"] = {"cached_tokens": 8}

HISTORY = [
    *START,
    {"role": "assistant", "content": "Looking."},
    {"role": "tool", "tool_call_id": "a", "name": "list_files", "content": "one"},
    {"role": "tool", "tool_call_id": "b", "name": "read_file", "content": "two"},
]


MARK = {"type": "ephemeral"}


class PromptCacheTests(SimpleTestCase):
    def send(self, model, answer, **kwargs):
        with FakeProvider(answer) as provider:
            client = LLMClient(model, api_key="k", base_url=provider.url)
            self.usage = client.complete(HISTORY, tools=TOOLS, **kwargs).usage
        return provider.last["body"]

    def test_claude_gets_a_marker_after_the_system_prompt_and_at_the_end(self):
        for model in ("anthropic/claude-x", "vertex_ai/claude-x"):
            with self.subTest(model):
                body = self.send(model, CLAUDE)
                self.assertEqual(body["system"], [{"type": "text", "text": "Be brief.", "cache_control": MARK}])
                self.assertEqual(body["messages"][-1]["content"][-1]["cache_control"], MARK)
                self.assertEqual(str(body).count("cache_control"), 2)
                self.assertEqual((self.usage.input, self.usage.cache_read, self.usage.cache_write), (1110, 900, 200))

    def test_claude_on_bedrock_gets_cache_points(self):
        body = self.send("bedrock/us.anthropic.claude-x", BEDROCK)
        point = {"cachePoint": {"type": "default"}}
        self.assertEqual(body["system"], [{"text": "Be brief."}, point])
        self.assertEqual(body["messages"][-1]["content"][-1], point)
        self.assertEqual((self.usage.input, self.usage.cache_read, self.usage.cache_write), (11, 3, 1))

    def test_asking_claude_for_the_answer_keeps_the_cache(self):
        """A changed tool_choice loses it, so the messages say not to call a
        tool, until the model does so all the same."""
        body = self.send("anthropic/claude-x", CLAUDE, allow_tools=False, insist=False)
        self.assertEqual(body["tool_choice"], {"type": "auto"})
        self.assertIn("cache_control", str(body))

        body = self.send("anthropic/claude-x", CLAUDE, allow_tools=False)
        self.assertEqual(body["tool_choice"], {"type": "none"})
        self.assertNotIn("cache_control", str(body))  # nothing would read it

        body = self.send("openai/gpt-x", OPENAI, allow_tools=False, insist=False)
        self.assertEqual(body["tool_choice"], "none")

    def test_everyone_else_caches_on_their_own(self):
        for model, answer, read in (
            ("openai/gpt-x", OPENAI, 8),
            ("gemini/gemini-x", GEMINI, 15),
            ("vertex_ai/gemini-x", GEMINI, 15),
            ("bedrock/vendor.other-model", BEDROCK, 3),
            ("ollama/qwen", test_openai_chat.answer("ok"), 0),
        ):
            with self.subTest(model):
                self.assertNotIn("cache", str(self.send(model, answer)).lower())
                self.assertEqual(self.usage.cache_read, read)
