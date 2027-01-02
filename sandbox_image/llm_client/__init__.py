"""GitGrit's own LLM client: one call, ``LLMClient.complete``, to every AI
provider we support, over plain HTTPS with the standard library. And the agent
loop on top of it, ``ToolLoop``.

It does only what that loop needs: a conversation, tools, a reply,
prompt caching, token counts and clear errors. No streaming, images or
embeddings.

One copy, two users. The sandbox image ships it next to ``llm.py`` (imported as
``llm_client``); the app imports the same files as ``sandbox_image.llm_client``.
So it may import nothing but the standard library and itself, by relative
import.

A provider is a row in ``providers.py``. Most speak OpenAI's chat format, so a
new one is usually that row alone; the four wire formats are in
``wire_formats/``.
"""
from .client import LLMClient
from .final_answer import FinalAnswer, FinalAnswerError
from .model_catalog import ModelCatalog
from .provider_error import ProviderError
from .providers import PROVIDERS
from .reply import Reply
from .token_usage import TokenUsage
from .tool_call import ToolCall
from .tool_loop import ToolLoop
from .tool_result import ToolResult

__all__ = [
    "PROVIDERS",
    "FinalAnswer",
    "FinalAnswerError",
    "LLMClient",
    "ModelCatalog",
    "ProviderError",
    "Reply",
    "TokenUsage",
    "ToolCall",
    "ToolLoop",
    "ToolResult",
]
