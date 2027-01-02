from django.test import SimpleTestCase

from sandbox_image.llm_client import LLMClient

from .conversation import START, two_turns
from .fake_provider import FakeProvider

TURN = [
    {"reasoningContent": {"reasoningText": {"text": "hm", "signature": "signed"}}},
    {"toolUse": {"toolUseId": "b1", "name": "list_files", "input": {}}},
    {"toolUse": {"toolUseId": "b2", "name": "read_file", "input": {"path": "a.md"}}},
]


def answer(content, stop="end_turn"):
    return {
        "output": {"message": {"role": "assistant", "content": content}},
        "stopReason": stop,
        "usage": {"inputTokens": 7, "outputTokens": 2, "cacheReadInputTokens": 3, "cacheWriteInputTokens": 1},
    }


class BedrockConverseTests(SimpleTestCase):
    def test_a_tool_turn_and_the_answer(self):
        with FakeProvider(answer(TURN, "tool_use"), answer([{"text": "fine"}])) as provider:
            first, last = two_turns(LLMClient("bedrock/vendor.model-v1:0", api_key="k", base_url=provider.url))

        self.assertEqual([(c.id, c.arguments) for c in first.tool_calls], [("b1", {}), ("b2", {"path": "a.md"})])
        self.assertEqual((last.text, last.usage.input, last.usage.output), ("fine", 11, 2))
        opening, final = provider.requests
        self.assertEqual(opening["path"], "/model/vendor.model-v1%3A0/converse")
        self.assertEqual(opening["headers"]["authorization"], "Bearer k")
        self.assertEqual(opening["body"]["system"], [{"text": "Be brief."}])
        spec = opening["body"]["toolConfig"]["tools"][1]["toolSpec"]
        self.assertEqual(spec["inputSchema"]["json"]["required"], ["path"])
        # Converse has no "no tool" choice and refuses an unknown one.
        self.assertNotIn("toolChoice", final["body"]["toolConfig"])
        self.assertEqual(final["body"]["inferenceConfig"], {"maxTokens": 99})
        self.assertEqual(final["body"]["messages"][1:], [
            {"role": "assistant", "content": TURN},
            {"role": "user", "content": [
                {"toolResult": {"toolUseId": "b1", "content": [{"text": "ran list_files"}]}},
                {"toolResult": {"toolUseId": "b2", "content": [{"text": "ran read_file"}]}},
                {"text": "Answer now."},
            ]},
        ])

    def test_an_arn_is_one_path_segment(self):
        arn = "arn:aws:bedrock:eu-west-1:111122223333:inference-profile/eu.vendor.model"
        with FakeProvider(answer([{"text": "{"}], "max_tokens")) as provider:
            reply = LLMClient(f"bedrock/{arn}", api_key="k", base_url=provider.url).complete(START)
        self.assertTrue(reply.cut_off)
        self.assertEqual(provider.last["path"].count("/"), 3)

    def test_an_empty_file_is_still_a_result(self):
        with FakeProvider(answer([{"text": "ok"}])) as provider:
            LLMClient("bedrock/m", api_key="k", base_url=provider.url).complete(
                [*START, {"role": "tool", "tool_call_id": "b1", "name": "read_file", "content": ""}]
            )
        result = provider.last["body"]["messages"][-1]["content"][-1]["toolResult"]
        self.assertEqual(result["content"], [{"text": "(empty)"}])
