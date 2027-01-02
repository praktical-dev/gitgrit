"""The agent loop: its bounds, what each call carries, and the turns it saves."""
from django.test import SimpleTestCase
from pydantic import BaseModel

from sandbox_image.llm_client import FinalAnswerError, Reply, ToolCall, ToolLoop


class Answer(BaseModel):
    name: str


ANSWER = Reply('{"name": "n"}')


def asks(*ids, path=None):
    """A turn that reads one file per id."""
    return Reply(tool_calls=[ToolCall(i, "read", {"path": path or i}) for i in ids])


class ToolLoopTests(SimpleTestCase):
    def run_loop(self, *replies, max_turns=4, max_calls=5):
        """Runs the loop against scripted replies. ``self.calls`` keeps what
        was sent, ``self.read`` the files read."""
        self.calls, self.read, self.log = [], [], []
        queue = list(replies)

        def complete(messages, **kwargs):
            self.calls.append({**kwargs, "messages": list(messages), "read": len(self.read)})
            return queue.pop(0)

        def read(path):
            self.read.append(path)
            return f"contents of {path}"

        loop = ToolLoop(
            complete, ["a tool"], {"read": read}, max_turns=max_turns, max_calls=max_calls,
            max_result_chars=100, log=self.log.append,
        )
        return loop.run("system", "instructions", Answer)

    def results(self, call=-1):
        return [m for m in self.calls[call]["messages"] if m["role"] == "tool"]

    def test_the_turn_that_stops_calling_tools_is_the_answer(self):
        self.assertEqual(self.run_loop(asks("a"), ANSWER).name, "n")
        self.assertEqual(len(self.calls), 2)  # no extra turn to ask for it
        system = self.calls[0]["messages"][0]["content"]
        self.assertTrue(system.startswith("system"))
        self.assertIn('"name"', system)  # the schema, from the start
        self.assertEqual(
            self.results(), [{"role": "tool", "tool_call_id": "a", "name": "read", "content": "contents of a"}]
        )

    def test_prose_is_followed_by_a_question_for_the_answer(self):
        self.assertEqual(self.run_loop(asks("a"), Reply("done"), ANSWER).name, "n")
        final = self.calls[-1]
        self.assertEqual((final["tools"], final["allow_tools"], final["insist"]), (["a tool"], False, False))

    def test_a_model_that_keeps_calling_tools_is_stopped(self):
        with self.assertRaisesRegex(FinalAnswerError, "called a tool"):
            self.run_loop(*[asks(f"c{i}") for i in range(6)])
        self.assertEqual(len(self.calls), 4 + 2)
        self.assertEqual([c.get("insist") for c in self.calls[-2:]], [False, True])
        self.assertEqual(self.calls[-2]["read"], len(self.read))  # none ran for the answer

    def test_calls_past_the_cap_get_a_result_but_do_not_run(self):
        ids = [f"c{i}" for i in range(7)]
        self.run_loop(asks(*ids), ANSWER)
        self.assertEqual(self.read, ids[:5])
        self.assertEqual([m["tool_call_id"] for m in self.results()], ids)
        self.assertEqual(["not executed" in m["content"] for m in self.results()], [False] * 5 + [True] * 2)

    def test_the_same_call_again_is_not_run_or_sent_twice(self):
        self.run_loop(asks("c1", path="a"), asks("c2", path="a"), asks("c3", path="b"), ANSWER)
        self.assertEqual(self.read, ["a", "b"])
        self.assertEqual(
            [m["content"] for m in self.results()],
            ["contents of a", "You already made this call; its result is above.", "contents of b"],
        )

    def test_a_tool_that_fails_or_does_not_exist_tells_the_model(self):
        wrong = Reply(tool_calls=[ToolCall("1", "read", {"file": "a"}), ToolCall("2", "write")])
        self.run_loop(wrong, ANSWER)
        failed, unknown = [m["content"] for m in self.results()]
        self.assertIn("Tool error", failed)
        self.assertEqual(unknown, "Unknown tool: write")
