from django.test import SimpleTestCase

from sandbox_image.llm_client import LLMClient, ProviderError

from .conversation import START, two_turns
from .fake_provider import FakeProvider

THINKING_TURN = [
    {"type": "thinking", "thinking": "", "signature": "signed"},
    {"type": "text", "text": "Looking."},
    {"type": "tool_use", "id": "t1", "name": "list_files", "input": {}},
    {"type": "tool_use", "id": "t2", "name": "read_file", "input": {"path": "a.md"}},
]


def answer(content, stop="end_turn", **usage):
    return {"content": content, "stop_reason": stop, "usage": {"input_tokens": 10, "output_tokens": 4, **usage}}


class AnthropicMessagesTests(SimpleTestCase):
    def test_a_tool_turn_and_the_answer(self):
        cached = {"cache_read_input_tokens": 5, "cache_creation_input_tokens": 1}
        with FakeProvider(
            answer(THINKING_TURN, "tool_use"), answer([{"type": "text", "text": "fine"}], **cached)
        ) as provider:
            first, last = two_turns(LLMClient("anthropic/claude-x", api_key="k", base_url=provider.url))

        self.assertEqual(first.text, "Looking.")
        self.assertEqual([(c.id, c.arguments) for c in first.tool_calls], [("t1", {}), ("t2", {"path": "a.md"})])
        self.assertEqual((last.text, last.usage.input, last.usage.output), ("fine", 16, 4))
        opening, final = provider.requests
        self.assertEqual(opening["path"], "/v1/messages")
        self.assertEqual(opening["headers"]["x-api-key"], "k")
        self.assertEqual(opening["headers"]["anthropic-version"], "2023-06-01")
        self.assertEqual(opening["body"]["system"][0]["text"], "Be brief.")
        self.assertEqual(opening["body"]["max_tokens"], 16000)
        self.assertEqual(opening["body"]["tools"][1]["input_schema"]["required"], ["path"])
        # The signature covers the tools: the same list, with no call allowed.
        self.assertEqual(final["body"]["tools"], opening["body"]["tools"])
        self.assertEqual(final["body"]["tool_choice"], {"type": "none"})
        self.assertEqual(final["body"]["messages"], [
            {"role": "user", "content": [{"type": "text", "text": "Check the docs."}]},
            {"role": "assistant", "content": THINKING_TURN},
            {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "t1", "content": "ran list_files"},
                {"type": "tool_result", "tool_use_id": "t2", "content": "ran read_file"},
                {"type": "text", "text": "Answer now."},
            ]},
        ])

    def test_an_empty_turn_is_left_out(self):
        with FakeProvider(answer([])) as provider:
            LLMClient("anthropic/x", api_key="k", base_url=provider.url).complete(
                [*START, {"role": "assistant", "content": ""}, {"role": "user", "content": "Again."}]
            )
        self.assertEqual([m["role"] for m in provider.last["body"]["messages"]], ["user"])

    def test_cut_off_and_refusal(self):
        refusal = {**answer([], "refusal"), "stop_details": {"category": "cyber"}}
        with FakeProvider(answer([{"type": "text", "text": "{"}], "max_tokens"), refusal) as provider:
            client = LLMClient("anthropic/x", api_key="k", base_url=provider.url)
            self.assertTrue(client.complete(START).cut_off)
            with self.assertRaisesRegex(ProviderError, "declined: cyber"):
                client.complete(START)
