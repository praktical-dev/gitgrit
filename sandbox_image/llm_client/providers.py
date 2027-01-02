"""Every AI provider GitGrit can call, by the name a workspace picks
(``LLMProviderType``). Adding one that speaks OpenAI's format is one row."""
from __future__ import annotations

from .provider import Provider
from .wire_formats import AnthropicMessages, BedrockConverse, GeminiGenerate, OpenAIChat, VertexGenerate

PROVIDERS: dict[str, Provider] = {
    p.name: p
    for p in (
        Provider("anthropic", AnthropicMessages, "https://api.anthropic.com/v1", base_path="/v1"),
        Provider("openai", OpenAIChat, "https://api.openai.com/v1", max_tokens_field="max_completion_tokens"),
        Provider(
            "azure",
            OpenAIChat,
            base_path="/openai/v1",
            key_header="api-key",
            max_tokens_field="max_completion_tokens",
        ),
        # The region is the base URL's: https://bedrock-runtime.<region>.amazonaws.com
        Provider("bedrock", BedrockConverse, "https://bedrock-runtime.us-west-2.amazonaws.com", lists_models=False),
        Provider("vertex_ai", VertexGenerate, lists_models=False),
        Provider("gemini", GeminiGenerate, "https://generativelanguage.googleapis.com/v1beta"),
        Provider("mistral", OpenAIChat, "https://api.mistral.ai/v1", base_path="/v1"),
        # Ollama has no tool_choice.
        Provider("ollama", OpenAIChat, "http://localhost:11434/v1", base_path="/v1", takes_tool_choice=False),
        Provider("xai", OpenAIChat, "https://api.x.ai/v1"),
        Provider("deepseek", OpenAIChat, "https://api.deepseek.com/v1"),
        Provider("groq", OpenAIChat, "https://api.groq.com/openai/v1"),
        # Hundreds of models, every one open to the key. Its plain /models answers
        # any key, a wrong one too.
        Provider(
            "openrouter",
            OpenAIChat,
            "https://openrouter.ai/api/v1",
            models_path="/models/user",
            listed_means_usable=True,
        ),
        Provider("litellm_proxy", OpenAIChat),
        # Anything else with this API: vLLM, LM Studio, a company's own gateway.
        Provider("openai_compatible", OpenAIChat),
    )
}
