from django.test import SimpleTestCase

from sandbox_image.llm_client import LLMClient, ProviderError

from .conversation import START, TOOLS, two_turns
from .fake_provider import FakeProvider

CALLS = [
    {"id": "c1", "type": "function", "function": {"name": "list_files", "arguments": "{}"}},
    {"id": "c2", "type": "function", "function": {"name": "read_file", "arguments": '{"path": "a.md"}'}},
]


def answer(content=None, finish="stop", **message):
    return {
        "choices": [{"message": {"role": "assistant", "content": content, **message}, "finish_reason": finish}],
        "usage": {"prompt_tokens": 12, "completion_tokens": 3, "total_tokens": 15},
    }


class OpenAIChatTests(SimpleTestCase):
    def test_a_tool_turn_and_the_answer(self):
        tool_turn = answer(finish="tool_calls", tool_calls=CALLS, reasoning_content="hm", annotations=[])
        with FakeProvider(tool_turn, answer("fine")) as provider:
            first, last = two_turns(LLMClient("openai/gpt-x", api_key="k", base_url=provider.url))

        self.assertEqual([(c.id, c.name, c.arguments) for c in first.tool_calls],
                         [("c1", "list_files", {}), ("c2", "read_file", {"path": "a.md"})])
        self.assertEqual((last.text, last.usage.input, last.usage.output, last.usage.total), ("fine", 12, 3, 15))
        opening, final = provider.requests
        self.assertEqual(opening["path"], "/chat/completions")
        self.assertEqual(opening["headers"]["authorization"], "Bearer k")
        self.assertEqual(opening["body"], {"model": "gpt-x", "messages": START, "tools": TOOLS, "tool_choice": "auto"})
        self.assertEqual(final["body"]["tool_choice"], "none")
        self.assertEqual(final["body"]["max_completion_tokens"], 99)
        self.assertEqual(final["body"]["messages"][2:], [
            # What the server adds for itself (``annotations``) does not go back.
            {"role": "assistant", "tool_calls": CALLS, "reasoning_content": "hm"},
            {"role": "tool", "tool_call_id": "c1", "content": "ran list_files"},
            {"role": "tool", "tool_call_id": "c2", "content": "ran read_file"},
            {"role": "user", "content": "Answer now."},
        ])

    def test_azure_has_its_own_path_and_key_header(self):
        with FakeProvider(answer("hi")) as provider:
            LLMClient("azure/my-deployment", api_key="k", base_url=provider.url).complete(START, max_tokens=5)
        self.assertEqual(provider.last["path"], "/openai/v1/chat/completions")
        self.assertEqual(provider.last["headers"]["api-key"], "k")
        self.assertNotIn("authorization", provider.last["headers"])
        self.assertEqual(provider.last["body"]["model"], "my-deployment")
        self.assertEqual(provider.last["body"]["max_completion_tokens"], 5)

    def test_ollama_gets_no_tool_choice_and_needs_no_path(self):
        with FakeProvider(answer("hi")) as provider:
            LLMClient("ollama/qwen", base_url=provider.url).complete(START, tools=TOOLS, allow_tools=False, max_tokens=5)
        self.assertEqual(provider.last["path"], "/v1/chat/completions")
        self.assertNotIn("tool_choice", provider.last["body"])
        self.assertNotIn("authorization", provider.last["headers"])
        self.assertEqual(provider.last["body"]["max_tokens"], 5)

    def test_a_gateway_is_called_at_exactly_the_address_given(self):
        for kind in ("litellm_proxy", "openai_compatible"):
            with self.subTest(kind), FakeProvider(answer("hi")) as provider:
                LLMClient(f"{kind}/team/qwen", api_key="k", base_url=f"{provider.url}/api/").complete(START)
                self.assertEqual(provider.last["path"], "/api/chat/completions")
                self.assertEqual(provider.last["body"]["model"], "team/qwen")

    def test_content_in_chunks_leaves_the_thinking_out(self):
        chunks = [{"type": "thinking", "thinking": [{"type": "text", "text": "hm"}]}, {"type": "text", "text": "fine"}]
        with FakeProvider(answer(chunks)) as provider:
            reply = LLMClient("mistral/m", api_key="k", base_url=provider.url).complete(START)
        self.assertEqual(reply.text, "fine")

    def test_cut_off_bad_arguments_and_refusal(self):
        broken = [{"id": "c", "function": {"name": "read_file", "arguments": '{"path": '}}]
        with FakeProvider(
            answer('{"a', finish="length"), answer(tool_calls=broken), answer(refusal="I can't help"), {"choices": []}
        ) as provider:
            client = LLMClient("openai/x", api_key="k", base_url=provider.url)
            self.assertTrue(client.complete(START).cut_off)
            self.assertEqual(client.complete(START).tool_calls[0].arguments, {})
            with self.assertRaisesRegex(ProviderError, "declined: I can't help"):
                client.complete(START)
            with self.assertRaisesRegex(ProviderError, "no choices"):
                client.complete(START)
