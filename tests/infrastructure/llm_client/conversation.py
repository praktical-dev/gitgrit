"""One conversation every wire format is tested with."""
from __future__ import annotations

from sandbox_image.llm_client import LLMClient, Reply

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List every file path.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a file.",
            "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
        },
    },
]
START = [{"role": "system", "content": "Be brief."}, {"role": "user", "content": "Check the docs."}]


def two_turns(client: LLMClient) -> tuple[Reply, Reply]:
    """The model calls its tools, gets their results, and is then asked for an
    answer without tools."""
    first = client.complete(START, tools=TOOLS)
    messages = [*START, first.as_message()]
    for call in first.tool_calls:
        messages.append({"role": "tool", "tool_call_id": call.id, "name": call.name, "content": f"ran {call.name}"})
    messages.append({"role": "user", "content": "Answer now."})
    return first, client.complete(messages, tools=TOOLS, allow_tools=False, max_tokens=99)
