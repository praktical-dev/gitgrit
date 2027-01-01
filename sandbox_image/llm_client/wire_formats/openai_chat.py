from __future__ import annotations

import json

from ..provider_error import ProviderError
from ..reply import Reply
from ..token_usage import TokenUsage
from ..tool_call import ToolCall
from .wire_format import WireFormat

# What goes back of a model's turn. Some servers reject fields they sent
# themselves, so not all of it; the reasoning ones are needed by models that
# think between tool calls.
_ECHOED = ("role", "content", "tool_calls", "reasoning_content", "reasoning_details")


class OpenAIChat(WireFormat):
    """OpenAI's ``/chat/completions``, which most providers also speak."""

    def completion_url(self, model: str) -> str:
        return f"{self._base}/chat/completions"

    def headers(self, api_key: str) -> dict:
        if not api_key:
            return {}
        if self._provider.key_header == "Authorization":
            return {"Authorization": f"Bearer {api_key}"}
        return {self._provider.key_header: api_key}

    def request(self, model, messages, tools, allow_tools, max_tokens) -> dict:
        body: dict = {"model": model, "messages": [self._message(m) for m in messages if self._says_something(m)]}
        if tools:
            body["tools"] = tools
            if self._provider.takes_tool_choice:
                body["tool_choice"] = "auto" if allow_tools else "none"
        if max_tokens:
            body[self._provider.max_tokens_field] = max_tokens
        return body

    def reply(self, data: dict) -> Reply:
        choices = data.get("choices") or []
        if not choices:
            raise ProviderError(self._provider.name, status_code=200, reason="the answer had no choices")
        message = choices[0].get("message") or {}
        finish = choices[0].get("finish_reason")
        text = self._text(message.get("content"))
        calls = [self._tool_call(c) for c in message.get("tool_calls") or []]
        if message.get("refusal") or (finish == "content_filter" and not text):
            raise ProviderError(
                self._provider.name,
                status_code=200,
                reason=f"the model declined: {message.get('refusal') or 'content filter'}",
            )
        usage = data.get("usage") or {}
        cached = usage.get("prompt_tokens_details") or {}
        echoed = {k: message[k] for k in _ECHOED if message.get(k)}
        return Reply(
            text=text,
            tool_calls=calls,
            usage=TokenUsage(
                usage.get("prompt_tokens") or 0,
                usage.get("completion_tokens") or 0,
                cache_read=cached.get("cached_tokens") or 0,
                cache_write=cached.get("cache_write_tokens") or 0,
            ),
            cut_off=finish == "length",
            native={**echoed, "role": "assistant"} if text or calls else None,
        )

    @staticmethod
    def _says_something(message: dict) -> bool:
        return message["role"] != "assistant" or bool(message.get("native") or message.get("content"))

    @staticmethod
    def _message(message: dict) -> dict:
        if message["role"] == "assistant":
            return message.get("native") or {"role": "assistant", "content": message["content"]}
        if message["role"] == "tool":
            return {"role": "tool", "tool_call_id": message["tool_call_id"], "content": message["content"]}
        return {"role": message["role"], "content": message["content"]}

    @staticmethod
    def _text(content) -> str:
        """Content is a string, or chunks when the model also thinks (Mistral)."""
        if isinstance(content, list):
            return "".join(c.get("text") or "" for c in content if isinstance(c, dict) and c.get("type") == "text")
        return content or ""

    @staticmethod
    def _tool_call(call: dict) -> ToolCall:
        function = call.get("function") or {}
        arguments = function.get("arguments") or {}
        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments)
            except ValueError:
                arguments = {}
        return ToolCall(
            call.get("id") or "", function.get("name") or "", arguments if isinstance(arguments, dict) else {}
        )
