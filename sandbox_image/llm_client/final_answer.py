from __future__ import annotations

import json
import re

from .reply import Reply

MAX_TOKENS = 16000  # a runaway answer stops here
ATTEMPTS = 2  # one repair turn when the JSON is invalid or cut off

_FENCE = re.compile(r"^```[a-zA-Z]*\s*|\s*```$")


class FinalAnswerError(RuntimeError):
    """The model never produced a valid final answer."""


class FinalAnswer:
    """Ends an agent loop: asks for the answer as JSON and validates it.

    The answer is asked for as plain text with the schema in the prompt, not
    through a provider's JSON mode. Gemini's Lite models degrade badly under
    constrained decoding: in staging runs on 2026-09-23 it collapsed monorepo
    maps to one component, emitted hundreds of invented technologies, or ran to
    the output cap, while the same conversation asked for plain JSON answered
    cleanly every time. Plain text works on every provider, so there is one
    code path.

    The loop's ``tools`` stay on the request, with tool use not allowed.
    Anthropic signs each thinking block against the ``tools`` it was created
    with and answers 400 when that list changes (seen on prod 2026-10-14).

    ``response_model`` is a Pydantic model class.
    """

    def __init__(self, response_model):
        self._model = response_model

    def ask(self, complete, messages: list[dict], tools: list[dict], on_rejected=None):
        """Returns a valid ``response_model``. ``complete`` has the signature
        of ``LLMClient.complete``. A reply that calls a tool, is cut off or
        does not validate gets one repair turn quoting the problem."""
        messages.append({"role": "user", "content": self._prompt()})
        problem = ""
        for attempt in range(1, ATTEMPTS + 1):
            reply = complete(messages, tools=tools, allow_tools=False, max_tokens=MAX_TOKENS)
            try:
                return self._parse(reply)
            except ValueError as exc:  # includes pydantic.ValidationError
                problem = str(exc)[:500]
            if on_rejected is not None:
                on_rejected(f"final answer attempt {attempt} rejected: {problem}")
            if attempt < ATTEMPTS:
                messages.append({"role": "assistant", "content": reply.text[:2000]})
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            f"That reply was rejected: {problem}. Reply again with "
                            "ONLY the JSON object, shorter if needed, matching the schema."
                        ),
                    }
                )
        raise FinalAnswerError(f"no valid final answer after {ATTEMPTS} attempts: {problem}")

    def _prompt(self) -> str:
        schema = json.dumps(self._model.model_json_schema(), separators=(",", ":"))
        return (
            "Provide your final answer now. Reply with ONLY one JSON object that "
            "matches this JSON Schema — no prose, no code fence, no tool calls. "
            "Fill every field you have evidence for.\n"
            f"JSON Schema: {schema}"
        )

    def _parse(self, reply: Reply):
        if reply.tool_calls:
            raise ValueError("the reply called a tool instead of answering")
        if reply.cut_off:
            raise ValueError(f"the answer hit the {MAX_TOKENS}-token limit and was cut off")
        try:
            return self._model.model_validate_json(self._json_in(reply.text))
        except ValueError as exc:
            raise ValueError(f"the answer was not valid: {exc}") from None

    @staticmethod
    def _json_in(text: str) -> str:
        """The JSON object in a reply, without a code fence or prose around it."""
        text = _FENCE.sub("", text.strip())
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end < start:
            raise ValueError("no JSON object in the reply")
        return text[start : end + 1]
