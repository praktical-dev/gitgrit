from __future__ import annotations

from urllib.parse import quote

from ..provider_error import ProviderError
from ..reply import Reply
from ..token_usage import TokenUsage
from ..tool_call import ToolCall
from .wire_format import EMPTY, WireFormat

_CACHE_POINT = {"cachePoint": {"type": "default"}}
_DECLINED = frozenset({"guardrail_intervened", "content_filtered"})


class BedrockConverse(WireFormat):
    """Amazon Bedrock's Converse API, for every model on Bedrock, signed in
    with a Bedrock API key (not an AWS access key)."""

    def completion_url(self, model: str) -> str:
        # A model can be an ARN: its ":" and "/" are part of one path segment.
        return f"{self._base}/model/{quote(model, safe='')}/converse"

    def headers(self, api_key: str) -> dict:
        return {"Authorization": f"Bearer {api_key}"}

    def request(self, model, messages, tools, allow_tools, max_tokens) -> dict:
        body: dict = {"messages": self._turns(messages)}
        system = self._system_text(messages)
        if system:
            body["system"] = [{"text": system}]
        if max_tokens:
            body["inferenceConfig"] = {"maxTokens": max_tokens}
        if tools:
            # Converse has no "call no tool" choice; the prompt has to ask.
            body["toolConfig"] = {
                "tools": [
                    {
                        "toolSpec": {
                            "name": t["function"]["name"],
                            "description": t["function"]["description"] or t["function"]["name"],
                            "inputSchema": {"json": t["function"]["parameters"]},
                        }
                    }
                    for t in tools
                ]
            }
        return body

    def mark_for_cache(self, model: str, body: dict) -> None:
        if "claude" not in model.lower():  # others may refuse the marker
            return
        if "system" in body:
            body["system"].append(_CACHE_POINT)
        last = body["messages"][-1]
        body["messages"][-1] = {**last, "content": [*last["content"], _CACHE_POINT]}

    def reply(self, data: dict) -> Reply:
        stop = data.get("stopReason")
        content = ((data.get("output") or {}).get("message") or {}).get("content") or []
        text = "".join(b.get("text") or "" for b in content)
        if stop in _DECLINED and not text:
            raise ProviderError(self._provider.name, status_code=200, reason=f"the model declined: {stop}")
        usage = data.get("usage") or {}
        return Reply(
            text=text,
            tool_calls=[
                ToolCall(b["toolUse"]["toolUseId"], b["toolUse"]["name"], b["toolUse"].get("input") or {})
                for b in content
                if "toolUse" in b
            ],
            usage=TokenUsage(
                (usage.get("inputTokens") or 0)
                + (usage.get("cacheReadInputTokens") or 0)
                + (usage.get("cacheWriteInputTokens") or 0),
                usage.get("outputTokens") or 0,
                cache_read=usage.get("cacheReadInputTokens") or 0,
                cache_write=usage.get("cacheWriteInputTokens") or 0,
            ),
            cut_off=stop == "max_tokens",
            native={"role": "assistant", "content": content} if content else None,
        )

    def _turns(self, messages: list[dict]) -> list[dict]:
        turns: list[dict] = []
        for m in messages:
            if m["role"] == "assistant":
                if m.get("native"):
                    self._add_turn(turns, "assistant", "content", m["native"]["content"])
                elif m["content"].strip():
                    self._add_turn(turns, "assistant", "content", [{"text": m["content"]}])
            elif m["role"] == "tool":
                result = {"toolUseId": m["tool_call_id"], "content": [{"text": m["content"] if m["content"].strip() else EMPTY}]}
                self._add_turn(turns, "user", "content", [{"toolResult": result}])
            elif m["role"] == "user":
                self._add_turn(turns, "user", "content", [{"text": m["content"]}])
        return turns
