from __future__ import annotations

from ..provider_error import ProviderError
from ..reply import Reply
from ..token_usage import TokenUsage
from ..tool_call import ToolCall
from .wire_format import WireFormat

DEFAULT_MAX_TOKENS = 16000  # the API requires a limit
_CACHE = {"cache_control": {"type": "ephemeral"}}


class AnthropicMessages(WireFormat):
    """Anthropic's Messages API."""

    def completion_url(self, model: str) -> str:
        return f"{self._base}/messages"

    def headers(self, api_key: str) -> dict:
        # 2026-10-21 only drops things we never send, and gateways that
        # speak this API may not know it yet.
        return {"x-api-key": api_key, "anthropic-version": "2023-06-01"}

    def request(self, model, messages, tools, allow_tools, max_tokens) -> dict:
        body: dict = {
            "model": model,
            "max_tokens": max_tokens or DEFAULT_MAX_TOKENS,
            "messages": self._turns(messages),
        }
        system = self._system_text(messages)
        if system:
            body["system"] = system
        if tools:
            body["tools"] = [
                {
                    "name": t["function"]["name"],
                    "description": t["function"]["description"],
                    "input_schema": t["function"]["parameters"],
                }
                for t in tools
            ]
            body["tool_choice"] = {"type": "auto" if allow_tools else "none"}
        return body

    def forbidding_tools_loses_cache(self, model: str) -> bool:
        return True  # a changed tool_choice does

    def mark_for_cache(self, model: str, body: dict) -> None:
        if "system" in body:
            body["system"] = [{"type": "text", "text": body["system"], **_CACHE}]
        last = body["messages"][-1]
        *before, block = last["content"]
        body["messages"][-1] = {**last, "content": [*before, {**block, **_CACHE}]}

    def reply(self, data: dict) -> Reply:
        if data.get("stop_reason") == "refusal":
            details = data.get("stop_details") or {}
            why = details.get("explanation") or details.get("category") or "no reason given"
            raise ProviderError(self._provider.name, status_code=200, reason=f"the model declined: {why}")
        content = data.get("content") or []
        usage = data.get("usage") or {}
        return Reply(
            text="".join(b.get("text") or "" for b in content if b.get("type") == "text"),
            tool_calls=[
                ToolCall(b["id"], b["name"], b.get("input") or {}) for b in content if b.get("type") == "tool_use"
            ],
            usage=TokenUsage(
                (usage.get("input_tokens") or 0)
                + (usage.get("cache_creation_input_tokens") or 0)
                + (usage.get("cache_read_input_tokens") or 0),
                usage.get("output_tokens") or 0,
                cache_read=usage.get("cache_read_input_tokens") or 0,
                cache_write=usage.get("cache_creation_input_tokens") or 0,
            ),
            cut_off=data.get("stop_reason") == "max_tokens",
            native={"role": "assistant", "content": content} if content else None,
        )

    def _turns(self, messages: list[dict]) -> list[dict]:
        turns: list[dict] = []
        for m in messages:
            if m["role"] == "assistant":
                if m.get("native"):
                    self._add_turn(turns, "assistant", "content", m["native"]["content"])
                elif m["content"].strip():
                    self._add_turn(turns, "assistant", "content", [{"type": "text", "text": m["content"]}])
            elif m["role"] == "tool":
                result = {"type": "tool_result", "tool_use_id": m["tool_call_id"], "content": m["content"]}
                self._add_turn(turns, "user", "content", [result])
            elif m["role"] == "user":
                self._add_turn(turns, "user", "content", [{"type": "text", "text": m["content"]}])
        return turns
