"""The dependency map's agent: its tools, and the usage it adds up."""
from unittest.mock import patch

from django.test import SimpleTestCase
from pydantic import BaseModel

from app.infrastructure.llm_agent import LLMAgent, tool
from sandbox_image.llm_client import LLMClient, Reply, TokenUsage, ToolCall


class Answer(BaseModel):
    name: str


class Box:
    @tool
    def read(self, path: str):
        """Read a file."""
        return f"contents of {path}"


class LLMAgentTests(SimpleTestCase):
    def test_it_runs_the_toolbox_and_adds_up_the_usage(self):
        usage = TokenUsage(2, 1, cache_read=1)
        replies = [
            Reply(tool_calls=[ToolCall("c1", "read", {"path": "a.txt", "made_up": 1})], usage=usage),
            Reply('{"name": "n"}', usage=usage),
        ]
        sent, log = [], []

        def complete(_client, messages, **kwargs):
            sent.append(list(messages))
            return replies.pop(0)

        agent = LLMAgent(model="gemini/x", api_key="k", log=log.append)
        with patch.object(LLMClient, "complete", complete):
            result = agent.run(toolbox=Box(), system_prompt="s", instructions="i", response_model=Answer)

        self.assertEqual(result.name, "n")
        self.assertEqual(sent[1][-1]["content"], "contents of a.txt")
        self.assertEqual(
            agent.usage,
            {"prompt_tokens": 4, "completion_tokens": 2, "total_tokens": 6,
             "cache_read_tokens": 2, "cache_write_tokens": 0, "calls": 2},
        )
        self.assertTrue(any(line.startswith("tool: read(") for line in log))
