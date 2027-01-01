from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass

from .final_answer import FinalAnswer
from .tool_call import ToolCall
from .tool_result import ToolResult

_REPEATED = "You already made this call; its result is above."
# Every turn sends the whole conversation again, on every provider.
_ONE_TURN = "Each turn is slow: make all the tool calls you can already think of in the same turn."


def _ignore(message: str) -> None:
    pass


@dataclass(frozen=True)
class ToolLoop:
    """Lets a model look around with tools until it can answer.

    The model is told the answer's format at the start, so the turn in which
    it stops calling tools is usually the answer itself. Only when it is not
    (prose, or a limit ended the loop) is it asked for one.

    The limits are there because a confused model must not loop forever or run
    up a bill.
    """

    complete: Callable  # with the signature of ``LLMClient.complete``
    tools: list[dict]
    functions: dict[str, Callable]  # by tool name
    max_turns: int
    max_calls: int
    max_result_chars: int
    max_list_chars: int | None = None
    cut_hint: str = ""
    log: Callable[[str], None] = _ignore
    warn: Callable[[str], None] = _ignore

    def run(self, system_prompt: str, instructions: str, response_model):
        """Returns a valid ``response_model`` instance."""
        final = FinalAnswer(response_model)
        # What every run shares comes first (tools, then this), so that a
        # provider's cache can serve it to the next run too.
        messages = [
            {"role": "system", "content": f"{system_prompt}\n\n{_ONE_TURN}\n\n{final.format}"},
            {"role": "user", "content": instructions},
        ]
        seen: set[str] = set()
        made = 0
        for turn in range(1, self.max_turns + 1):
            reply = self.complete(messages, tools=self.tools)
            if not reply.tool_calls:
                answer = final.read(reply)
                if answer is not None:
                    self.log(f"iteration {turn}: model answered")
                    return answer
                self.log(f"iteration {turn}: model finished gathering evidence")
                break
            messages.append(reply.as_message())
            for call in reply.tool_calls:
                # Every call gets a result, even one that is not run: Anthropic
                # refuses the next request otherwise (400 "tool_use ids were
                # found without tool_result blocks"), seen on staging
                # 2026-10-15 with Haiku 5.5.
                if made >= self.max_calls:
                    content = (
                        f"Tool-call limit ({self.max_calls}) reached; this call was not executed. "
                        "Answer with what you have."
                    )
                else:
                    made += 1
                    content = self._run(call, seen)
                messages.append({"role": "tool", "tool_call_id": call.id, "name": call.name, "content": content})
            if made >= self.max_calls:
                self.log(f"reached tool-call cap ({self.max_calls}); stopping")
                break
        return final.ask(self.complete, messages, self.tools, on_rejected=self.warn)

    def _run(self, call: ToolCall, seen: set[str]) -> str:
        arguments = ", ".join(f"{k}={v!r}" for k, v in call.arguments.items())
        key = call.name + json.dumps(call.arguments, sort_keys=True)
        if key in seen:
            self.log(f"tool: {call.name}({arguments}) → repeated, not run")
            return _REPEATED
        seen.add(key)
        function = self.functions.get(call.name)
        try:
            value = function(**call.arguments) if function else f"Unknown tool: {call.name}"
        except Exception as exc:  # noqa: BLE001 — the model hears about it and goes on
            value = f"Tool error: {exc}"
        result = ToolResult(value)
        self.log(f"tool: {call.name}({arguments}) → {result.summary}")
        return result.text(self.max_result_chars, self.max_list_chars, self.cut_hint)
