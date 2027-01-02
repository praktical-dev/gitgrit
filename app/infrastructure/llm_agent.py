"""A small, reusable in-process agentic LLM loop.

Generalised from the in-sandbox standard loop (``sandbox_image/llm.py``): the
model is given tool schemas, decides for itself what to inspect, we execute the
tools and feed results back until it returns a structured (Pydantic) result.

The loop itself (``ToolLoop``) and the client that calls the model are the ones
standards use, in ``sandbox_image/llm_client``.

Unlike the standard loop this runs in-process (e.g. in the background worker), so
the caller passes a plain object whose ``@tool``-marked methods back the tools.
Those methods may touch the network/DB directly — there's no sandbox boundary,
because this loop only reads (config files, etc.) and never executes untrusted
code.
"""
from __future__ import annotations

import inspect

from sandbox_image.llm_client import LLMClient, ToolLoop

# Hard guardrails — a confused model must not loop forever or run up a bill.
# Every call re-sends the whole conversation, so capping tool calls / result
# size is what keeps cumulative input tokens under provider rate limits.
MAX_ITERATIONS = 12  # model round-trips per run()
MAX_TOOL_CALLS = 25  # total tool executions per run()
MAX_TOOL_RESULT_CHARS = 8000  # cap each tool result fed back to the model


def tool(method):
    """Mark a method as an LLM-callable tool."""
    method.__llm_tool__ = True
    return method


_PY_TO_JSON = {
    str: "string",
    int: "integer",
    float: "number",
    bool: "boolean",
    list: "array",
    dict: "object",
}


def _annotation_info(annotation):
    """Return (json_type, description|None) for a parameter annotation.

    Understands ``typing.Annotated[T, "description"]`` and unwraps
    optionals/unions (``T | None``) to their first concrete type.
    """
    description = None
    if hasattr(annotation, "__metadata__"):  # typing.Annotated[T, "desc"]
        description = str(annotation.__metadata__[0])
        annotation = annotation.__origin__
    if annotation is inspect.Parameter.empty:
        return "string", description
    args = getattr(annotation, "__args__", None)
    if args:  # e.g. str | None -> str
        annotation = next((a for a in args if a is not type(None)), str)
    return _PY_TO_JSON.get(annotation, "string"), description


def _tool_schema(name, method):
    """Build an OpenAI-style function schema from a method signature + docstring."""
    properties = {}
    required = []
    for pname, param in inspect.signature(method).parameters.items():
        if pname == "self":
            continue
        json_type, description = _annotation_info(param.annotation)
        prop = {"type": json_type}
        if description:
            prop["description"] = description
        properties[pname] = prop
        if param.default is inspect.Parameter.empty:
            required.append(pname)
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": (inspect.getdoc(method) or "").strip(),
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
            },
        },
    }


def _make_caller(method):
    """Wrap a bound method so it ignores any kwargs the model invents."""
    valid = {p for p in inspect.signature(method).parameters if p != "self"}

    def call(**kwargs):
        return method(**{k: v for k, v in kwargs.items() if k in valid})

    return call


def make_tools(toolbox):
    """Return ``(schemas, dispatch)`` from the ``@tool``-marked methods on an object."""
    schemas = []
    dispatch = {}
    for name, member in inspect.getmembers(toolbox, predicate=callable):
        if getattr(member, "__llm_tool__", False):
            schemas.append(_tool_schema(name, member))
            dispatch[name] = _make_caller(member)
    return schemas, dispatch


class LLMAgent:
    """Runs the agentic loop for one model, with a caller-supplied toolbox.

    ``usage`` accumulates token counts across the run so callers can persist
    cost. ``log`` is an optional callable ``(str) -> None`` for tracing.
    """

    def __init__(self, *, model, api_key=None, base_url=None, log=None):
        self._client = LLMClient(model, api_key=api_key, base_url=base_url)
        self._log = log
        self.usage = {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            # Part of prompt_tokens, kept apart because they're priced apart.
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
            "calls": 0,
        }

    def _emit(self, message):
        if self._log is not None:
            self._log(message)

    def _complete(self, messages, **kwargs):
        reply = self._client.complete(messages, on_retry=self._emit, **kwargs)
        self.usage["prompt_tokens"] += reply.usage.input
        self.usage["completion_tokens"] += reply.usage.output
        self.usage["total_tokens"] += reply.usage.total
        self.usage["cache_read_tokens"] += reply.usage.cache_read
        self.usage["cache_write_tokens"] += reply.usage.cache_write
        self.usage["calls"] += 1
        return reply

    def run(self, *, toolbox, system_prompt, instructions, response_model):
        """Drive the loop, then return a validated ``response_model`` instance."""
        tool_schemas, dispatch = make_tools(toolbox)
        return ToolLoop(
            self._complete,
            tool_schemas,
            dispatch,
            max_turns=MAX_ITERATIONS,
            max_calls=MAX_TOOL_CALLS,
            max_result_chars=MAX_TOOL_RESULT_CHARS,
            log=self._emit,
            warn=self._emit,
        ).run(system_prompt, instructions, response_model)
