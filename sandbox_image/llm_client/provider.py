from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Provider:
    """How to reach one AI provider: its address and its small differences."""

    name: str
    wire_format: type
    # "" when every customer has their own address, so a base URL is required.
    default_base_url: str = ""
    # Added to a base URL that does not have it, for providers people usually
    # give as a bare host.
    base_path: str = ""
    # OpenAI-style providers: where the key goes, and two fields that vary.
    key_header: str = "Authorization"
    max_tokens_field: str = "max_tokens"
    takes_tool_choice: bool = True
    # Can a key list its models, and does listing one mean it may use it?
    lists_models: bool = True
    models_path: str = "/models"
    listed_means_usable: bool = False

    def base_url(self, given: str | None = None) -> str:
        base = (given or "").strip().rstrip("/") or self.default_base_url
        if not base:
            raise ValueError("This provider needs a base URL: each customer has their own address.")
        if not base.startswith(("https://", "http://")):
            raise ValueError("The base URL must start with https:// or http://.")
        if self.base_path and self.base_path not in base:
            base += self.base_path
        return base
