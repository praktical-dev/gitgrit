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
    """An agent loop's answer: its format, for the start of the conversation,
    and a question at the end when the model did not give one by itself.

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
        messages.append(
            {
                "role": "user",
                "content": f"Provide your final answer now. Do not call a tool. {self._object}",
            }
        )
        problem = ""
        for attempt in range(1, ATTEMPTS + 1):
            # A model that called a tool all the same is stopped from it the
            # second time, whatever that costs (``insist``).
            reply = complete(
                messages, tools=tools, allow_tools=False, insist=attempt > 1, max_tokens=MAX_TOKENS
            )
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

    @property
    def format(self) -> str:
        """Tells the model, before it starts, how its answer must look."""
        return f"When you have enough evidence, stop calling tools and give your final answer. {self._object}"

    def read(self, reply: Reply):
        """The answer in a reply, None when it holds no valid one."""
        try:
            return self._parse(reply)
        except ValueError:
            return None

    @property
    def _object(self) -> str:
        schema = self._model.model_json_schema()
        # Named apart from the schema: with a long optional list in it, models
        # fill the list and forget these (staging, 2027-01-01, Haiku 4.5).
        required = ", ".join(schema.get("required", []))
        always = f" Always include: {required}." if required else ""
        return (
            "Reply with ONLY one JSON object that matches this JSON Schema, no prose and "
            f"no code fence. Fill every field you have evidence for.{always}\n"
            f"JSON Schema: {json.dumps(self._without_titles(schema), separators=(',', ':'))}"
        )

    @classmethod
    def _without_titles(cls, schema):
        """The schema without the titles Pydantic adds: they repeat the field
        names, and every turn sends them again."""
        if isinstance(schema, list):
            return [cls._without_titles(s) for s in schema]
        if not isinstance(schema, dict):
            return schema
        return {
            k: cls._without_titles(v) for k, v in schema.items() if not (k == "title" and isinstance(v, str))
        }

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
