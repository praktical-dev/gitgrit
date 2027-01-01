"""Unit tests for the in-sandbox LLM agentic loop (sandbox_image/llm.py).

No real model is called: the client's ``complete`` is replaced by scripted
replies, over a MockProvider repo.
"""
import json
import sys
from pathlib import Path
from unittest.mock import patch

from django.test import SimpleTestCase

SANDBOX_DIR = Path(__file__).resolve().parents[1] / "sandbox_image"
# As in the sandbox image, where these files are top-level modules.
if str(SANDBOX_DIR) not in sys.path:
    sys.path.insert(0, str(SANDBOX_DIR))

import llm as llm_mod  # noqa: E402
from llm_client import LLMClient, Reply, TokenUsage, ToolCall  # noqa: E402


def _is_final(call):
    return call.get("allow_tools") is False


def _verdict(passed=True, reason="ok"):
    return json.dumps({"passed": passed, "reason": reason, "violations": []})


class Scripted:
    """Stands in for ``LLMClient.complete``: ``loop`` answers the loop's calls
    by number, and the final call gets ``final``."""

    def __init__(self, loop, final):
        self.calls = []
        self._loop = loop
        self._final = final

    def __call__(self, messages, **kwargs):
        self.calls.append({**kwargs, "messages": list(messages)})
        if _is_final(kwargs):
            return Reply(self._final, usage=TokenUsage(10, 5, cache_read=7, cache_write=3))
        return self._loop(sum(1 for c in self.calls if not _is_final(c)))


def _one_tool_then_stop(n):
    if n == 1:
        return Reply(tool_calls=[ToolCall("call_1", "list_files")], usage=TokenUsage(20, 8))
    return Reply("enough evidence", usage=TokenUsage(5, 2))


def _llm(model="anthropic/claude-x", **kwargs):
    return llm_mod.LLM({"reasoning": {"model": model, "base_url": "", "api_key": "k"}}, _mock_project(), **kwargs)


def _mock_project():
    from project_context import ProjectContext
    from providers.factory import create_provider

    return ProjectContext(create_provider("mock", "p", None))


class SandboxLLMTests(SimpleTestCase):
    def test_tools_are_derived_from_project_context(self):
        schemas, dispatch = llm_mod.make_project_tools(_mock_project())

        by_name = {s["function"]["name"]: s["function"] for s in schemas}
        # Exactly the @tool-marked ProjectContext methods are exposed.
        assert set(by_name) == {
            "get_file_content",
            "list_files",
            "get_languages",
            "get_metadata",
            "get_members",
            "get_contributors",
            "get_default_branch",
            "get_topics",
            "get_file_last_commit_date",
            "get_file_size",
            "read_file_lines",
            "get_repository_file_content",
            "list_repository_files",
        }
        assert set(dispatch) == set(by_name)
        # Description comes from the method docstring; params from type hints.
        assert by_name["list_files"]["description"].startswith("List every file path")
        path_param = by_name["get_file_content"]["parameters"]
        assert path_param["properties"]["path"]["type"] == "string"
        assert path_param["properties"]["path"]["description"]  # from Annotated
        assert path_param["required"] == ["path"]
        # Dispatch actually calls through to the project.
        everything = dispatch["list_files"]()
        assert isinstance(everything, list)
        directory = next(f for f in everything if "/" in f).split("/")[0]
        under = dispatch["list_files"](path=f"./{directory}/")
        assert under == [f for f in everything if f.startswith(directory + "/")]
        assert dispatch["list_repository_files"](path="/") == everything


    def evaluate(self, obj, scripted, instructions="check docs"):
        with patch.object(LLMClient, "complete", lambda _client, messages, **kw: scripted(messages, **kw)):
            return obj.reasoning.evaluate(instructions)

    def test_loop_runs_tools_and_returns_structured_verdict(self):
        scripted = Scripted(_one_tool_then_stop, _verdict(reason="Docs are clear"))
        obj = _llm()
        verdict = self.evaluate(obj, scripted)

        assert verdict.passed is True
        assert verdict.reason == "Docs are clear"
        # two loop calls (tool, then stop) + one final call
        assert obj.usage["calls"] == 3
        assert obj.usage["total_tokens"] == 50
        # ... and per model, for the host to bill
        [per_model] = obj.usage["by_model"].values()
        assert per_model["calls"] == 3 and per_model["model"] == "anthropic/claude-x"
        assert per_model["prompt_tokens"] + per_model["completion_tokens"] == 50
        # the list_files tool result was fed back into the conversation
        final = scripted.calls[-1]
        assert any(m.get("role") == "tool" for m in final["messages"])
        # and the final call keeps the loop's tools: Anthropic refuses its own
        # signed thinking when that list changes
        assert final["tools"] == scripted.calls[0]["tools"]
        for counted in (obj.usage, per_model):
            assert (counted["cache_read_tokens"], counted["cache_write_tokens"]) == (7, 3)

    def test_the_models_citations_are_recorded_as_evidence(self):
        from evidence import EvidenceRecorder

        scripted = Scripted(_one_tool_then_stop, json.dumps({
            "passed": False, "reason": "No license", "violations": [],
            "evidence": [
                {"kind": "file_absent", "path": "LICENSE*", "supports": "fail", "claim": "No license file"},
                {"path": "README.md", "start_line": 1, "quote": "# Mock", "supports": "pass", "claim": "Has a title"},
            ],
        }))
        recorder = EvidenceRecorder(_mock_project())
        verdict = self.evaluate(_llm(evidence=recorder), scripted)

        assert len(verdict.evidence) == 2
        assert [i["kind"] for i in recorder.items] == ["file_absent", "quote"]
        assert recorder.items[1]["supports"] == "pass"
        # the model is told to cite exact text GitGrit will re-read, and how
        system = scripted.calls[0]["messages"][0]["content"]
        assert "re-reads every citation" in system
        assert '"supports"' in system

    def test_unconfigured_role_raises(self):
        with self.assertRaises(llm_mod.LLMRoleNotConfigured):
            _llm().code.evaluate("nope")

    def test_logger_records_tools_and_verdict(self):
        from standard_log import StandardLogger

        logger = StandardLogger()
        self.evaluate(_llm(logger=logger), Scripted(_one_tool_then_stop, _verdict()))

        messages = [e["message"] for e in logger.entries]
        assert any("starting evaluation" in m for m in messages)
        assert any(m.startswith("tool: list_files(") for m in messages)
        assert any("verdict passed=True" in m for m in messages)
        # every entry is a structured record with a wall-clock timestamp
        assert all(set(e) >= {"level", "message", "ts"} for e in logger.entries)

    def test_loop_respects_max_iterations(self):
        always = Scripted(lambda n: Reply(tool_calls=[ToolCall(f"c{n}", "list_files")]), _verdict(False, "looped"))
        verdict = self.evaluate(_llm(), always)

        assert sum(1 for c in always.calls if not _is_final(c)) == llm_mod.MAX_ITERATIONS
        assert verdict.passed is False

    def test_every_requested_tool_call_gets_a_result_even_past_the_cap(self):
        """Same bug as the in-process loop (staging 2026-10-15): a dangling
        tool_use id makes Anthropic reject the final request with 400."""
        ids = [f"c{i}" for i in range(llm_mod.MAX_TOOL_CALLS + 2)]
        burst = Scripted(lambda n: Reply(tool_calls=[ToolCall(i, "list_files") for i in ids]), _verdict())
        verdict = self.evaluate(_llm(), burst, "burst")

        assert verdict.passed is True
        answered = [m for m in burst.calls[-1]["messages"] if m["role"] == "tool"]
        assert [m["tool_call_id"] for m in answered] == ids
        assert all("not executed" in m["content"] for m in answered[llm_mod.MAX_TOOL_CALLS :])
