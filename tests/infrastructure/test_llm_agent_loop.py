"""The dependency map's agent loop: its bounds, and what each call carries."""
from unittest.mock import patch

from django.test import SimpleTestCase
from pydantic import BaseModel

from app.infrastructure import llm_agent
from app.infrastructure.llm_agent import LLMAgent, tool
from sandbox_image.llm_client import FinalAnswerError, LLMClient, Reply, TokenUsage, ToolCall


class Answer(BaseModel):
    name: str


class Box:
    def __init__(self):
        self.reads = 0

    @tool
    def read(self, path: str):
        """Read a file."""
        self.reads += 1
        return f"contents of {path}"


def _asks(*ids):
    return Reply(tool_calls=[ToolCall(i, "read", {"path": "a.txt"}) for i in ids], usage=TokenUsage(2, 1, cache_read=1))


DONE = Reply("done", usage=TokenUsage(2, 1, cache_read=1))


class LLMAgentLoopTests(SimpleTestCase):
    def run_agent(self, *replies):
        """Runs the agent against scripted replies. ``self.calls`` keeps what
        was sent, with how many tools had run by then."""
        self.calls, self.box = [], Box()
        queue = list(replies)

        def complete(_client, messages, **kwargs):
            self.calls.append({**kwargs, "messages": list(messages), "reads": self.box.reads})
            return queue.pop(0)

        self.agent = LLMAgent(model="gemini/x", api_key="k")
        with patch.object(LLMClient, "complete", complete):
            return self.agent.run(toolbox=self.box, system_prompt="s", instructions="i", response_model=Answer)

    def test_tools_run_and_their_results_go_back(self):
        result = self.run_agent(_asks("c1"), DONE, Reply('{"name": "n"}', usage=TokenUsage(2, 1, cache_read=1)))
        self.assertEqual(result.name, "n")
        self.assertEqual(
            self.calls[1]["messages"][-1],
            {"role": "tool", "tool_call_id": "c1", "name": "read", "content": "contents of a.txt"},
        )
        self.assertEqual(
            self.agent.usage,
            {"prompt_tokens": 6, "completion_tokens": 3, "total_tokens": 9,
             "cache_read_tokens": 3, "cache_write_tokens": 0, "calls": 3},
        )

    def test_the_final_call_keeps_the_loop_tools_but_allows_none(self):
        """Real capture, prod 2026-10-14: Anthropic signs each thinking block
        against the ``tools`` list of the request that produced it, and answers
        400 when a later request has another list."""
        self.run_agent(_asks("c1"), DONE, Reply("not json"), Reply('{"name": "n"}'))
        loop, final = self.calls[:2], self.calls[2:]
        for call in loop:
            self.assertNotIn("allow_tools", call)
            self.assertNotIn("max_tokens", call)
            self.assertTrue(call["cache"])
        for call in final:
            self.assertEqual(call["tools"], loop[0]["tools"])
            self.assertFalse(call["allow_tools"])
            # Forbidding tools drops Claude's cache: a write would be wasted.
            self.assertNotIn("cache", call)

    def test_it_ends_when_the_model_never_stops_calling_tools(self):
        with self.assertRaisesRegex(FinalAnswerError, "called a tool"):
            self.run_agent(*[_asks(f"c{i}") for i in range(llm_agent.MAX_ITERATIONS + 5)])
        self.assertEqual(len(self.calls), llm_agent.MAX_ITERATIONS + 2)
        self.assertLessEqual(self.box.reads, llm_agent.MAX_TOOL_CALLS)
        self.assertEqual(self.calls[-2]["reads"], self.box.reads)  # none ran for the final answer

    def test_calls_past_the_cap_get_a_result_but_do_not_run(self):
        """Staging 2026-10-15 (Haiku 5.5): a tool call with no result makes
        Anthropic reject the next request with a 400."""
        cap = llm_agent.MAX_TOOL_CALLS
        ids = [f"c{i}" for i in range(cap + 2)]
        result = self.run_agent(_asks(*ids), Reply('{"name": "capped"}'))
        self.assertEqual(result.name, "capped")
        self.assertEqual(self.box.reads, cap)
        answered = [m for m in self.calls[-1]["messages"] if m["role"] == "tool"]
        self.assertEqual([m["tool_call_id"] for m in answered], ids)
        self.assertEqual(["not executed" in m["content"] for m in answered], [False] * cap + [True] * 2)
