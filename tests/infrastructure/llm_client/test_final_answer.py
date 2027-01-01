from django.test import SimpleTestCase
from pydantic import BaseModel

from sandbox_image.llm_client import FinalAnswer, FinalAnswerError, Reply, ToolCall


class Answer(BaseModel):
    name: str
    kind: str = "other"


class FinalAnswerTests(SimpleTestCase):
    def ask(self, *replies):
        self.calls = []
        queue = list(replies)

        def complete(messages, **kwargs):
            self.calls.append({**kwargs, "messages": list(messages)})
            return queue.pop(0)

        return FinalAnswer(Answer).ask(complete, [], ["a tool"])

    def test_asks_for_json_and_keeps_the_tools_but_forbids_them(self):
        self.assertEqual(self.ask(Reply('{"name": "api", "kind": "service"}')), Answer(name="api", kind="service"))
        [call] = self.calls
        self.assertEqual((call["tools"], call["allow_tools"], call["max_tokens"]), (["a tool"], False, 16000))
        self.assertFalse(call["insist"])
        self.assertIn('"name"', call["messages"][-1]["content"])

    def test_a_fence_or_prose_around_the_json_is_fine(self):
        for text in ('```json\n{"name": "a"}\n```', 'Here: {"name": "a"} hope that helps'):
            self.assertEqual(self.ask(Reply(text)).name, "a")

    def test_a_bad_answer_gets_one_repair_turn(self):
        bad = {
            "not valid": Reply('{"kind": "service"}'),
            "no JSON": Reply(""),
            "token limit": Reply('{"name": "a', cut_off=True),
            "called a tool": Reply(tool_calls=[ToolCall("c", "read")]),
        }
        for problem, reply in bad.items():
            with self.subTest(problem):
                self.assertEqual(self.ask(reply, Reply('{"name": "x"}')).name, "x")
                first, repair = self.calls
                self.assertIn(problem, repair["messages"][-1]["content"])
                self.assertEqual([m["role"] for m in repair["messages"][1:]], ["assistant", "user"])
                self.assertEqual(repair["tools"], first["tools"])
                self.assertFalse(repair["allow_tools"])
                self.assertTrue(repair["insist"])

    def test_the_format_names_the_required_fields_and_skips_titles(self):
        class Titled(BaseModel):
            title: str
            notes: list[str] = []

        text = FinalAnswer(Titled).format
        self.assertIn("Always include: title.", text)
        self.assertIn('"properties":{"title":{"type":"string"}', text)  # a field of that name stays
        self.assertNotIn('"title":"', text)

    def test_an_answer_given_unasked_is_read(self):
        final = FinalAnswer(Answer)
        self.assertEqual(final.read(Reply('{"name": "a"}')).name, "a")
        for reply in (Reply("I have seen enough."), Reply('{"name": "a"}', cut_off=True), Reply('{"kind": "x"}')):
            self.assertIsNone(final.read(reply))

    def test_two_bad_answers_end_it(self):
        with self.assertRaisesRegex(FinalAnswerError, "after 2 attempts.*no JSON"):
            self.ask(Reply("sorry"), Reply("sorry"))
