"""Which requests ask the provider to cache, and how cached tokens are read."""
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


class PromptCacheTests(SimpleTestCase):
    def send(self, model, answer, **kwargs):
        with FakeProvider(answer, answer) as provider:
            client = LLMClient(model, api_key="k", base_url=provider.url)
            self.usage = client.complete(HISTORY, tools=TOOLS, **kwargs).usage
            marked = provider.last["body"]
            client.complete(HISTORY, tools=TOOLS)
        return marked, provider.last["body"]

    def test_claude_gets_one_marker_on_the_last_block(self):
        for model in ("anthropic/claude-x", "vertex_ai/claude-x"):
            with self.subTest(model):
                marked, plain = self.send(model, CLAUDE, cache=True)
                self.assertEqual(
                    marked["messages"][-1]["content"][-1].pop("cache_control"), {"type": "ephemeral"}
                )
                self.assertEqual(marked, plain)
                self.assertEqual((self.usage.input, self.usage.cache_read, self.usage.cache_write), (1110, 900, 200))

    def test_claude_on_bedrock_gets_a_cache_point(self):
        marked, plain = self.send("bedrock/us.anthropic.claude-x", BEDROCK, cache=True)
        self.assertEqual(marked["messages"][-1]["content"].pop(), {"cachePoint": {"type": "default"}})
        self.assertEqual(marked, plain)
        self.assertEqual((self.usage.input, self.usage.cache_read, self.usage.cache_write), (11, 3, 1))

    def test_everyone_else_caches_on_their_own(self):
        for model, answer, read in (
            ("openai/gpt-x", OPENAI, 8),
            ("gemini/gemini-x", GEMINI, 15),
            ("vertex_ai/gemini-x", GEMINI, 15),
            ("bedrock/vendor.other-model", BEDROCK, 3),
            ("ollama/qwen", test_openai_chat.answer("ok"), 0),
        ):
            with self.subTest(model):
                marked, plain = self.send(model, answer, cache=True)
                self.assertEqual(marked, plain)
                self.assertEqual(self.usage.cache_read, read)
