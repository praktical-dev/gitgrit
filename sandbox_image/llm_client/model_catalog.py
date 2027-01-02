from __future__ import annotations

from .http_transport import HttpTransport
from .providers import PROVIDERS


class ModelCatalog:
    """The models one provider lists for a key."""

    def __init__(self, provider: str, *, api_key: str = "", base_url: str | None = None):
        self._provider = PROVIDERS[provider]
        self._api_key = api_key
        self._base_url = base_url

    def names(self, *, timeout: float) -> list[str]:
        """Empty for a provider that has no list a key can read. Raises
        ``ProviderError`` when the provider refuses or cannot be reached."""
        if not self._provider.lists_models:
            return []
        wire = self._provider.wire_format(self._provider, self._base_url)
        http = HttpTransport(self._provider.name, secret=self._api_key)
        return wire.model_names(http.get(wire.models_url(), wire.headers(self._api_key), timeout=timeout))
