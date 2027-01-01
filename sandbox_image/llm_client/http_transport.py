from __future__ import annotations

import http.client
import json
import urllib.error
import urllib.request

from .no_redirects import NoRedirects
from .provider_error import ProviderError


class HttpTransport:
    """JSON over HTTPS. Every failure comes out as a ``ProviderError``.

    Honours ``HTTPS_PROXY`` and ``SSL_CERT_FILE`` (the operator's own CA), as
    ``urllib`` does.
    """

    def __init__(self, provider: str, secret: str = ""):
        self._provider = provider
        self._secret = secret
        self._opener = urllib.request.build_opener(NoRedirects)
        # Cloudflare, in front of some providers (Groq), refuses urllib's own.
        self._opener.addheaders = [("User-Agent", "GitGrit")]

    def get(self, url: str, headers: dict, *, timeout: float) -> dict:
        return self._send(urllib.request.Request(url, headers=headers), timeout)

    def post(self, url: str, headers: dict, body: dict, *, timeout: float) -> dict:
        request = urllib.request.Request(
            url,
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", **headers},
            method="POST",
        )
        return self._send(request, timeout)

    def _send(self, request: urllib.request.Request, timeout: float) -> dict:
        try:
            with self._opener.open(request, timeout=timeout) as response:
                text = response.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            with exc:
                raise ProviderError.from_response(
                    self._provider,
                    exc.code,
                    exc.read().decode("utf-8", "replace"),
                    secret=self._secret,
                    retry_after=exc.headers.get("retry-after"),
                ) from None
        except TimeoutError:
            raise ProviderError(self._provider, reason=f"timed out after {timeout:.0f}s") from None
        except (OSError, http.client.HTTPException) as exc:
            reason = getattr(exc, "reason", None) or exc
            raise ProviderError(self._provider, reason=f"could not connect: {reason}") from None
        except ValueError:
            # http.client quotes the header it refuses, which is the key.
            raise ProviderError(self._provider, reason="the API key or address has characters HTTP does not allow") from None
        try:
            data = json.loads(text)
        except ValueError:
            data = None
        if not isinstance(data, dict):
            raise ProviderError(self._provider, status_code=200, reason="the answer was not JSON", body=text[:500])
        return data
