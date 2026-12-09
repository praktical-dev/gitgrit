"""Prompt caching: which models get a breakpoint, and how cache hits are read."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from litellm.types.utils import Usage
from pydantic import BaseModel

from app.infrastructure import llm_agent
from app.infrastructure.llm_agent import LLMAgent, tool
from app.infrastructure.prompt_cache import PromptCache

ROOT = Path(__file__).resolve().parents[2]
BREAKPOINT = [{"location": "message", "index": -1}]


class PromptCacheTests(SimpleTestCase):
    def test_only_claude_on_anthropic_and_bedrock_gets_a_breakpoint(self):
        cases = {
            "anthropic/claude-haiku-5-5": True,
            "bedrock/us.anthropic.claude-sonnet-5-5": True,
            "bedrock/amazon.nova-pro-v1:0": False,
            "openai/gpt-5": False,  # caches on its own
            "gemini/gemini-3-flash": False,  # implicit caching
            "vertex_ai/claude-haiku-5-5": False,  # not verified yet
            "ollama/qwen3": False,
            "": False,
        }
        for model, expected in cases.items():
            with self.subTest(model=model):
                cache = PromptCache(model)
                assert cache.enabled is expected
                assert bool(cache.request_kwargs()) is expected

    def test_request_kwargs_put_one_breakpoint_on_the_last_message(self):
        kwargs = PromptCache("anthropic/claude-x").request_kwargs()
        assert kwargs == {"cache_control_injection_points": BREAKPOINT}
        # A fresh copy each time: LiteLLM pops from what it is handed.
        kwargs["cache_control_injection_points"].clear()
        assert PromptCache("anthropic/claude-x").request_kwargs()["cache_control_injection_points"] == BREAKPOINT

    def test_tokens_reads_cache_hits_and_writes_off_litellm_usage(self):
        usage = Usage(
            prompt_tokens=1200, completion_tokens=50, total_tokens=1250,
            cache_read_input_tokens=900, cache_creation_input_tokens=200,
        )
        assert PromptCache.tokens(usage) == (900, 200)
        assert PromptCache.tokens(Usage(prompt_tokens=10, completion_tokens=1, total_tokens=11)) == (0, 0)
        assert PromptCache.tokens(None) == (0, 0)

    def test_sandbox_copy_matches_the_app_copy(self):
        # The sandbox image can't import app code, so the class is copied.
        def code(path):
            text = path.read_text()
            return text[text.index('"""', 3) + 3:]  # everything after the module docstring

        assert code(ROOT / "sandbox_image" / "prompt_cache.py") == code(ROOT / "app" / "infrastructure" / "prompt_cache.py")


class Answer(BaseModel):
    name: str


class Box:
    @tool
    def read(self, path: str):
        """Read a file."""
        return f"contents of {path}"


def _reply(content=None, tool_calls=None):
    msg = SimpleNamespace(content=content, tool_calls=tool_calls)
    msg.model_dump = lambda: {"role": "assistant", "content": content, "tool_calls": []}
    return SimpleNamespace(choices=[SimpleNamespace(message=msg, finish_reason="stop")], usage=None)


def _call(name, args):
    return SimpleNamespace(id="c1", function=SimpleNamespace(name=name, arguments=args))


class AgentCachingTests(SimpleTestCase):
    def _run(self, model):
        replies = [_reply(tool_calls=[_call("read", '{"path": "a"}')]), _reply("done"), _reply('{"name": "api"}')]
        calls = []

        def fake(**kwargs):
            calls.append(kwargs)
            return replies.pop(0)

        with patch.object(llm_agent.litellm, "completion", side_effect=fake):
            LLMAgent(model=model).run(toolbox=Box(), system_prompt="s", instructions="i", response_model=Answer)
        return calls

    def test_claude_loop_calls_carry_a_breakpoint_but_the_final_answer_does_not(self):
        *loop, final = self._run("anthropic/claude-x")
        assert all(c["cache_control_injection_points"] == BREAKPOINT for c in loop)
        # tool_choice changes on the final call, which drops Anthropic's
        # message cache: a write there would never be read.
        assert "cache_control_injection_points" not in final

    def test_other_providers_get_no_breakpoint(self):
        assert all("cache_control_injection_points" not in c for c in self._run("openai/gpt-5"))
