"""LLM support for standards — runs entirely inside the sandbox.

Exposes an ``llm`` object to standard authors with a fixed set of role
attributes (``llm.reasoning``, ``llm.code``). Each role runs an agentic loop:
the model is given tools bound to the token-bearing ``ProjectContext`` and
decides for itself what to inspect; we execute the tools and feed the results
back until the model returns a structured verdict.

Security boundary: the model never sees the repo access token. It only ever
sees tool *signatures* (JSON schemas) and tool *results*. The closure over
``project`` — which holds the token — is the only thing that touches the repo.

The loop logs its process (role/model, each tool call, token usage, the final
verdict) into the run's StandardLogger so authors can see what the model did when
a standard fails.
"""
from __future__ import annotations

import inspect
from typing import Literal

from llm_client import LLMClient, ToolLoop
from pydantic import BaseModel

# Hard guardrails. A confused model must not loop forever or run up a bill.
# These also seed the future per-workspace token-budget feature. The caps also
# keep cumulative input tokens down: every call re-sends the whole conversation,
# so reading fewer/smaller files is what keeps us under provider rate limits.
MAX_ITERATIONS = 12  # model round-trips per evaluate()
MAX_TOOL_CALLS = 20  # total tool executions per evaluate()
MAX_TOOL_RESULT_CHARS = 6000  # cap each tool result fed back to the model
MAX_LIST_CHARS = 12000  # a file list may be longer: about 300 paths

_SYSTEM_PROMPT = (
    "You are evaluating a software repository against an engineering standard. "
    "Use the provided tools to inspect the repository yourself: list files, read "
    "the ones that matter, and gather enough concrete evidence to make a fair "
    "judgment. Do not assume — verify by reading. Read large or minified files "
    "in pages with read_file_lines.\n\n"
    "Back the verdict with evidence, whether it passes or fails: for each "
    "point it rests on, cite the file path, the line numbers read_file_lines "
    "showed, and the exact text copied character for character (without the "
    "'N: ' line-number prefix): the shortest text that proves the point, such "
    "as one value rather than its whole line. Say whether the citation supports "
    "passing or failing, and what it shows. To rest on a file existing or "
    "missing, cite it with kind 'file_present' or 'file_absent' and no quote. "
    "GitGrit re-reads every citation from the repository and flags any that do "
    "not match the file, so never cite text you did not read."
)


class Citation(BaseModel):
    """One piece of evidence a model cites (``evidence.EvidenceRecorder``)."""

    kind: Literal["quote", "file_present", "file_absent"] = "quote"
    path: str
    start_line: int | None = None
    end_line: int | None = None
    # Optional cursors (1-based, end exclusive); GitGrit finds the span of
    # ``quote`` on its lines when they are left out.
    start_column: int | None = None
    end_column: int | None = None
    quote: str = ""
    supports: Literal["pass", "fail"]
    claim: str


class StandardVerdict(BaseModel):
    """Default structured result authors get back from ``role.evaluate``."""

    passed: bool
    reason: str
    violations: list[str] = []
    evidence: list[Citation] = []


class LLMRoleNotConfigured(RuntimeError):
    """Raised when a standard uses a role the workspace hasn't configured."""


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

    Understands ``typing.Annotated[T, "description"]`` and unwraps optionals /
    unions (``T | None``) to their first concrete type."""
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
    """Build an OpenAI-style function schema from a ProjectContext method's
    signature and docstring."""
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


def make_project_tools(project):
    """Return ``(tool_schemas, dispatch)`` derived from the ``@tool``-marked
    methods on ``project`` (a ProjectContext).

    The schemas are generated from each method's signature + docstring, so the
    tool set is always in sync with ProjectContext — adding a documented,
    ``@tool``-marked method is all it takes to expose a new tool. The model
    sees only the schemas, never ``project`` or its token.
    """
    schemas = []
    dispatch = {}
    for name, member in inspect.getmembers(project, predicate=callable):
        if getattr(member, "__llm_tool__", False):
            schemas.append(_tool_schema(name, member))
            dispatch[name] = _make_caller(member)
    return schemas, dispatch


class _RoleRunner:
    """Runs the agentic loop for one role. Accumulates token usage into the
    shared ``usage`` dict owned by the parent ``LLM`` so the entrypoint can
    report totals regardless of how many roles a standard touches, and records
    its process into the optional logger."""

    def __init__(self, role_name, model, base_url, api_key, project, usage, logger, provider_id=None, model_name=None, evidence=None):
        self._role_name = role_name
        self._model = model
        self._client = LLMClient(model, api_key=api_key, base_url=base_url)
        # Who the host bills this role's tokens to: its provider and the
        # model's own name (``model`` is "provider_type/name").
        self._provider_id = provider_id
        self._model_name = model_name or model
        self._project = project
        self._usage = usage
        self._logger = logger
        self._evidence = evidence

    def _emit(self, message):
        if self._logger is not None:
            self._logger.info(message)

    def _warn(self, message):
        if self._logger is not None:
            self._logger.warning(message)

    def _complete(self, messages, **kwargs):
        reply = self._client.complete(messages, on_retry=self._warn, **kwargs)
        prompt, completion = reply.usage.input, reply.usage.output
        self._usage["prompt_tokens"] += prompt
        self._usage["completion_tokens"] += completion
        self._usage["total_tokens"] += reply.usage.total
        # Part of prompt_tokens, kept apart because they're priced apart.
        self._usage["cache_read_tokens"] += reply.usage.cache_read
        self._usage["cache_write_tokens"] += reply.usage.cache_write
        self._usage["calls"] += 1
        # Per model too: roles can use different models, priced apart.
        per_model = self._usage.setdefault("by_model", {}).setdefault(
            self._model,
            {"provider_id": self._provider_id, "model": self._model_name,
             "prompt_tokens": 0, "completion_tokens": 0, "calls": 0,
             "cache_read_tokens": 0, "cache_write_tokens": 0},
        )
        per_model["prompt_tokens"] += prompt
        per_model["completion_tokens"] += completion
        per_model["cache_read_tokens"] += reply.usage.cache_read
        per_model["cache_write_tokens"] += reply.usage.cache_write
        per_model["calls"] += 1
        return reply

    def evaluate(self, instructions, response_model=StandardVerdict):
        """Run the loop, then return a validated ``response_model`` instance."""
        self._emit(f"llm.{self._role_name}: starting evaluation with {self._model}")
        tool_schemas, dispatch = make_project_tools(self._project)
        verdict = ToolLoop(
            self._complete,
            tool_schemas,
            dispatch,
            max_turns=MAX_ITERATIONS,
            max_calls=MAX_TOOL_CALLS,
            max_result_chars=MAX_TOOL_RESULT_CHARS,
            max_list_chars=MAX_LIST_CHARS,
            cut_hint="read the rest in pages with read_file_lines",
            log=self._emit,
            warn=self._warn,
        ).run(_SYSTEM_PROMPT, instructions, response_model)
        passed = getattr(verdict, "passed", None)
        citations = getattr(verdict, "evidence", None) or []
        self._emit(
            f"llm.{self._role_name}: verdict passed={passed} with {len(citations)} citation(s) "
            f"({self._usage['total_tokens']} tokens, {self._usage['calls']} calls, "
            f"{self._usage['cache_read_tokens']} read from cache)"
        )
        if self._evidence is not None:
            for citation in citations:
                raw = citation.model_dump() if hasattr(citation, "model_dump") else dict(citation)
                # read_file_lines numbers long lines' pieces; cite the file's lines.
                self._evidence.cite(raw, display_lines=True)
        return verdict


class LLM:
    """The object passed to standards as ``llm``. Roles are a fixed, static set
    — the workspace assigns a provider+model to each, but cannot add new ones."""

    def __init__(self, roles_config, project, logger=None, evidence=None):
        # roles_config: {"reasoning": {"model","base_url","api_key"}, "code": {...}}
        self._roles_config = roles_config or {}
        self._project = project
        self._logger = logger
        # Where the models' citations go (``evidence.EvidenceRecorder``).
        self._evidence = evidence
        self.usage = {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
            "calls": 0,
        }

    def _role(self, name):
        cfg = self._roles_config.get(name)
        if not cfg:
            raise LLMRoleNotConfigured(
                f"LLM role '{name}' is not configured for this workspace. "
                f"Configure it under Workspace Settings → LLM."
            )
        return _RoleRunner(
            name,
            cfg["model"],
            cfg.get("base_url"),
            cfg.get("api_key"),
            self._project,
            self.usage,
            self._logger,
            provider_id=cfg.get("provider_id"),
            model_name=cfg.get("model_name"),
            evidence=self._evidence,
        )

    @property
    def reasoning(self):
        return self._role("reasoning")

    @property
    def code(self):
        return self._role("code")
