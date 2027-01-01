from django.test import SimpleTestCase

from sandbox_image.llm_client import LLMClient, ProviderError

from .conversation import START, two_turns
from .fake_provider import FakeProvider

SIGNED_TURN = [
    {"functionCall": {"name": "list_files", "args": {}}, "thoughtSignature": "signed"},
    {"functionCall": {"id": "g2", "name": "read_file", "args": {"path": "a.md"}}},
]


def answer(parts, finish="STOP"):
    return {
        "candidates": [{"content": {"role": "model", "parts": parts}, "finishReason": finish}],
        "usageMetadata": {"promptTokenCount": 20, "candidatesTokenCount": 4, "thoughtsTokenCount": 6},
    }


class GeminiGenerateTests(SimpleTestCase):
    def test_a_tool_turn_and_the_answer(self):
        with FakeProvider(
            answer(SIGNED_TURN), answer([{"text": "hm", "thought": True}, {"text": "fine"}])
        ) as provider:
            first, last = two_turns(LLMClient("gemini/gemini-x", api_key="k", base_url=provider.url))

        self.assertEqual([c.name for c in first.tool_calls], ["list_files", "read_file"])
        self.assertEqual((last.text, last.usage.input, last.usage.output), ("fine", 20, 10))
        opening, final = provider.requests
        self.assertEqual(opening["path"], "/models/gemini-x:generateContent")
        self.assertEqual(opening["headers"]["x-goog-api-key"], "k")
        self.assertEqual(opening["body"]["systemInstruction"], {"parts": [{"text": "Be brief."}]})
        no_arguments, with_path = opening["body"]["tools"][0]["functionDeclarations"]
        self.assertNotIn("parameters", no_arguments)
        self.assertEqual(with_path["parameters"]["required"], ["path"])
        self.assertEqual(final["body"]["toolConfig"], {"functionCallingConfig": {"mode": "NONE"}})
        self.assertEqual(final["body"]["generationConfig"], {"maxOutputTokens": 99})
        self.assertEqual(final["body"]["contents"][1:], [
            {"role": "model", "parts": SIGNED_TURN},
            {"role": "user", "parts": [
                # Gemini gave this call no id, so it gets none back.
                {"functionResponse": {"name": "list_files", "response": {"result": "ran list_files"}}},
                {"functionResponse": {"name": "read_file", "response": {"result": "ran read_file"}, "id": "g2"}},
            ]},
            {"role": "user", "parts": [{"text": "Answer now."}]},
        ])

    def test_cut_off_and_blocked(self):
        with FakeProvider(
            answer([{"text": "{"}], "MAX_TOKENS"), {"promptFeedback": {"blockReason": "SAFETY"}}
        ) as provider:
            client = LLMClient("gemini/x", api_key="k", base_url=provider.url)
            self.assertTrue(client.complete(START).cut_off)
            with self.assertRaisesRegex(ProviderError, "blocked: SAFETY"):
                client.complete(START)
