from __future__ import annotations

import json
import re

_RETRY_IN = re.compile(r"retry in (\d+(?:\.\d+)?)s", re.IGNORECASE)
# Gemini answers a model outside the key's tier with a 429 whose quota is 0.
_ZERO_QUOTA = re.compile(r'"quotaValue"\s*:\s*"0"|\blimit:\s*0\b')
_OUTAGES = frozenset({500, 502, 503, 504, 529})


class ProviderError(RuntimeError):
    """An AI provider refused, failed or could not be reached.

    ``status_code`` is the HTTP status, None when there was no answer.
    ``reason`` is the provider's own sentence, ``body`` its whole answer. The
    API key is cut out of all of them: some providers quote it back.
    """

    def __init__(
        self,
        provider: str,
        *,
        status_code: int | None = None,
        reason: str = "",
        body: str = "",
        retry_after: float | None = None,
    ):
        self.provider = provider
        self.status_code = status_code
        self.reason = reason
        self.body = body
        self._retry_after = retry_after
        super().__init__(f"{self._headline()}: {reason}" if reason else self._headline())

    @classmethod
    def from_response(
        cls, provider: str, status: int, body: str, *, secret: str = "", retry_after: str | None = None
    ) -> "ProviderError":
        if secret:
            body = body.replace(secret, "***")
        try:
            wait = float(retry_after) if retry_after else None
        except ValueError:  # the header may also be a date
            wait = None
        return cls(provider, status_code=status, reason=cls._reason_in(body), body=body, retry_after=wait)

    @property
    def is_rate_limit(self) -> bool:
        """Told to slow down. Not an empty account or a model the key can never
        use, which some providers also answer with 429."""
        return self.status_code == 429 and not self.is_out_of_quota

    @property
    def is_out_of_quota(self) -> bool:
        return "insufficient_quota" in self.body or bool(_ZERO_QUOTA.search(self.body))

    @property
    def is_outage(self) -> bool:
        return self.status_code in _OUTAGES

    @property
    def retry_after(self) -> float | None:
        """Seconds the provider asked us to wait, if it said."""
        if self._retry_after is not None:
            return self._retry_after
        found = _RETRY_IN.search(self.body)
        return float(found.group(1)) if found else None

    def _headline(self) -> str:
        if self.status_code is None:
            return f"AI provider {self.provider} did not answer"
        if self.status_code == 200:
            return f"AI provider {self.provider} gave no usable answer"
        if self.status_code == 429 and self.is_out_of_quota:
            return f"AI provider {self.provider} says the key is out of quota (HTTP 429)"
        if self.status_code == 429:
            return f"AI provider {self.provider} hit a rate limit (HTTP 429)"
        verb = "refused the request" if self.status_code < 500 else "failed"
        return f"AI provider {self.provider} {verb} (HTTP {self.status_code})"

    @staticmethod
    def _reason_in(body: str) -> str:
        """The readable sentence in an error body, whatever its shape."""
        try:
            data = json.loads(body)
        except ValueError:
            return " ".join(body.split())[:500]
        if isinstance(data, list) and data:
            data = data[0]
        if not isinstance(data, dict):
            return str(data)[:500]
        error = data.get("error")
        nested = error.get("message") if isinstance(error, dict) else error
        found = nested or data.get("message") or data.get("Message") or data.get("detail")
        text = found if isinstance(found, str) else json.dumps(found or data)
        return " ".join(text.split())[:500]
