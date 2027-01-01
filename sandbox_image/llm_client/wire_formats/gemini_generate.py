from __future__ import annotations

import uuid

from ..provider_error import ProviderError
from ..reply import Reply
from ..token_usage import TokenUsage
from ..tool_call import ToolCall
from .wire_format import WireFormat

# Marks an id we made up because Gemini gave none; it is not sent back.
_LOCAL_ID = "local-"


class GeminiGenerate(WireFormat):
    """Google's ``generateContent``."""

    def completion_url(self, model: str) -> str:
        return f"{self._base}/models/{model}:generateContent"

    def headers(self, api_key: str) -> dict:
        return {"x-goog-api-key": api_key}

    def request(self, model, messages, tools, allow_tools, max_tokens) -> dict:
        body: dict = {"contents": self._contents(messages)}
        system = self._system_text(messages)
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        if max_tokens:
            body["generationConfig"] = {"maxOutputTokens": max_tokens}
        if tools:
            body["tools"] = [{"functionDeclarations": [self._declaration(t["function"]) for t in tools]}]
            body["toolConfig"] = {"functionCallingConfig": {"mode": "AUTO" if allow_tools else "NONE"}}
        return body

    def reply(self, data: dict) -> Reply:
        candidates = data.get("candidates") or []
        if not candidates:
            why = (data.get("promptFeedback") or {}).get("blockReason") or "no candidates"
            raise ProviderError(self._provider.name, status_code=200, reason=f"the prompt was blocked: {why}")
        parts = (candidates[0].get("content") or {}).get("parts") or []
        usage = data.get("usageMetadata") or {}
        return Reply(
            text="".join(p.get("text") or "" for p in parts if not p.get("thought")),
            tool_calls=[
                ToolCall(
                    p["functionCall"].get("id") or _LOCAL_ID + uuid.uuid4().hex,
                    p["functionCall"].get("name") or "",
                    p["functionCall"].get("args") or {},
                )
                for p in parts
                if "functionCall" in p
            ],
            usage=TokenUsage(
                (usage.get("promptTokenCount") or 0) + (usage.get("toolUsePromptTokenCount") or 0),
                (usage.get("candidatesTokenCount") or 0) + (usage.get("thoughtsTokenCount") or 0),
                cache_read=usage.get("cachedContentTokenCount") or 0,
            ),
            cut_off=candidates[0].get("finishReason") == "MAX_TOKENS",
            # Whole parts: a function call's thoughtSignature must come back.
            native={"role": "model", "parts": parts} if parts else None,
        )

    def model_names(self, data: dict) -> list[str]:
        """Chat models only: embedding and image models can't run an agent."""
        return [
            m["name"].removeprefix("models/")
            for m in data.get("models") or []
            if isinstance(m, dict)
            and m.get("name")
            and "generateContent" in (m.get("supportedGenerationMethods") or ["generateContent"])
        ]

    @staticmethod
    def _declaration(function: dict) -> dict:
        declaration = {"name": function["name"], "description": function["description"]}
        # An object with no properties is not a valid schema here.
        if function["parameters"].get("properties"):
            declaration["parameters"] = function["parameters"]
        return declaration

    def _contents(self, messages: list[dict]) -> list[dict]:
        contents: list[dict] = []
        previous = None
        for m in messages:
            if m["role"] == "assistant":
                if m.get("native"):
                    contents.append(m["native"])
                elif m["content"].strip():
                    contents.append({"role": "model", "parts": [{"text": m["content"]}]})
            elif m["role"] == "tool":
                response = {"name": m["name"], "response": {"result": m["content"]}}
                if not m["tool_call_id"].startswith(_LOCAL_ID):
                    response["id"] = m["tool_call_id"]
                part = {"functionResponse": response}
                if previous == "tool":  # one turn's results go together
                    contents[-1]["parts"].append(part)
                else:
                    contents.append({"role": "user", "parts": [part]})
            elif m["role"] == "user":
                contents.append({"role": "user", "parts": [{"text": m["content"]}]})
            previous = m["role"]
        return contents
